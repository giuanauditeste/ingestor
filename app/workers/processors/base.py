from abc import ABC, abstractmethod
from typing import List, Optional, Dict, Any, Tuple
import json
from sqlalchemy.orm import Session
from app.database import SessionLocal
from app.models import Request, Status, TaskType, Epic, Feature, UserStory, Task, Bug, Issue, PBI, TestCase, Action, WBS
from app.utils import rabbitmq
from app.agents.llm_agent import LLMAgent, InvalidModelError
from app.core.config import settings
from datetime import datetime
import pika
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError
import logging
from uuid import UUID
from app.utils.logger import setup_logger

logger = setup_logger(__name__)

PARENT_MODEL_MAP = {
    TaskType.EPIC: Epic,
    TaskType.FEATURE: Feature,
    TaskType.USER_STORY: UserStory,
    TaskType.TASK: Task,
    TaskType.BUG: Bug,
    TaskType.ISSUE: Issue,
    TaskType.PBI: PBI,
    TaskType.TEST_CASE: TestCase,
}

class WorkItemProcessor(ABC):
    def __init__(self):
        self.db: Session = SessionLocal()
        self.producer = rabbitmq.RabbitMQProducer()
        self.llm_agent = LLMAgent()
        self.parent_model_map = PARENT_MODEL_MAP

    @abstractmethod
    def _process_item(
        self,
        task_type_enum: TaskType,
        parent: Optional[int],
        prompt_tokens: int,
        completion_tokens: int,
        work_item_id: Optional[str],
        parent_board_id: Optional[str],
        generated_text: str,
        artifact_id: Optional[int] = None,
        project_id: Optional[UUID] = None,
        parent_type: Optional[TaskType] = None,
        platform: Optional[str] = None
    ) -> Tuple[List[int], int]:
        pass

    def process(
        self,
        request_id_interno: str,
        task_type: str,
        prompt_data: dict,
        language: Optional[str] = "português",
        parent_type_str: Optional[str] = None,
        llm_config: Optional[dict] = None,
        work_item_id: Optional[str] = None,
        parent_board_id: Optional[str] = None,
        type_test: Optional[str] = None,
        artifact_id: Optional[int] = None,
        project_id_str: Optional[str] = None,
        platform: Optional[str] = None
    ):
        project_id: Optional[UUID] = None
        db_request: Optional[Request] = None
        task_type_enum: Optional[TaskType] = None

        try:
            logger.info(f"Iniciando processamento de {task_type} para request {request_id_interno}")

            try:
                task_type_enum = TaskType(task_type)
            except ValueError:
                logger.error(f"❌ [CREATOR] Task type inválido: {task_type}")
                self._handle_initial_error(request_id_interno, f"Task type inválido: {task_type}")
                return

            if project_id_str:
                try:
                    project_id = UUID(project_id_str)
                except ValueError:
                    self._handle_initial_error(request_id_interno, f"Project ID inválido (formato UUID esperado): {project_id_str}")
                    return

            db_request = self.db.query(Request).filter(Request.request_id == request_id_interno).first()
            if not db_request:
                logger.error(f"Requisição {request_id_interno} não encontrada no banco")
                return

            if project_id is None and db_request.project_id:
                 project_id = db_request.project_id

            parent_id_hierarquico: Optional[int] = None
            parent_type_enum_hierarquico: Optional[TaskType] = None

            if artifact_id is not None:
                existing_item_info = self._get_original_parent_info(task_type_enum, artifact_id)
                if existing_item_info:
                    parent_id_hierarquico = existing_item_info.get("parent_id")
                    parent_type_enum_hierarquico = existing_item_info.get("parent_type")
                    if project_id is None and existing_item_info.get("project_id"):
                         project_id = existing_item_info.get("project_id")
                if not existing_item_info or (parent_id_hierarquico is None and parent_type_enum_hierarquico is None and task_type_enum != TaskType.EPIC):
                     logger.warning(f"Não foi possível determinar o pai hierárquico original para reprocessamento do artefato {artifact_id} ({task_type_enum.value}). Continuando.")
            else:
                if db_request.parent:
                    try:
                        parent_id_hierarquico = int(db_request.parent)
                    except (ValueError, TypeError):
                         self._handle_processing_error(db_request, task_type_enum, f"Parent ID inválido no registro da requisição: {db_request.parent}", project_id)
                         return

                if parent_type_str:
                    try:
                        parent_type_enum_hierarquico = TaskType(parent_type_str)
                    except ValueError:
                        self._handle_processing_error(db_request, task_type_enum, f"Parent type inválido: {parent_type_str}", project_id)
                        return

                if parent_id_hierarquico is not None and parent_type_enum_hierarquico is None and task_type_enum != TaskType.EPIC:
                    self._handle_processing_error(db_request, task_type_enum, "Parent ID fornecido sem Parent Type.", project_id)
                    return
                
                if parent_id_hierarquico is not None and parent_type_enum_hierarquico is not None:
                    if parent_type_enum_hierarquico != TaskType.PROJECT:
                        if not self._validate_parent_exists(parent_id_hierarquico, parent_type_enum_hierarquico):
                            self._handle_processing_error(db_request, task_type_enum, f"Pai não encontrado: ID={parent_id_hierarquico}, Tipo={parent_type_enum_hierarquico.value}", project_id)
                            return
                    else:
                        logger.info(f"Validação de existência pulada para pai tipo 'project' (ID={parent_id_hierarquico}).")
            
            try:
                effective_language = language if language else "português"
                processed_prompt_data = self.process_prompt_data(prompt_data, type_test, effective_language)

                if llm_config:
                    self.configure_llm_agent(self.llm_agent, llm_config)
                
                # Adicionar task_type ao llm_config para configuração automática de max_tokens
                if llm_config is None:
                    llm_config = {}
                llm_config["task_type"] = task_type_enum.value

                llm_response = self.llm_agent.generate_text(processed_prompt_data, llm_config)
                
                generated_text = llm_response["text"]
                prompt_tokens = llm_response["prompt_tokens"]
                completion_tokens = llm_response["completion_tokens"]

                logger.info(f"Tokens utilizados - {task_type_enum.value}: {prompt_tokens}/{completion_tokens}")
                logger.info(f"Processando {task_type_enum.value} para persistência")
                
                item_ids, new_version = self._process_item(
                    task_type_enum=task_type_enum,
                    parent=parent_id_hierarquico,
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                    work_item_id=work_item_id,
                    parent_board_id=parent_board_id,
                    generated_text=generated_text,
                    artifact_id=artifact_id,
                    project_id=project_id,
                    parent_type=parent_type_enum_hierarquico,
                    platform=platform
                )
                
                logger.info(f"Item processado com sucesso. IDs: {item_ids}, Versão: {new_version}")

                self.db.commit()
                logger.info(f"Commit realizado com sucesso para request {request_id_interno}")
                
                self.update_request_status(request_id_interno, Status.COMPLETED)
                self.send_notification(
                    request_id=request_id_interno,
                    project_id=project_id,
                    parent=str(parent_id_hierarquico) if parent_id_hierarquico is not None else None,
                    parent_type=parent_type_enum_hierarquico.value if parent_type_enum_hierarquico else None,
                    task_type=task_type_enum.value,
                    status=Status.COMPLETED,
                    error_message=None,
                    item_ids=item_ids,
                    version=new_version,
                    work_item_id=work_item_id,
                    parent_board_id=parent_board_id,
                    is_reprocessing=(artifact_id is not None),
                    platform=platform
                )
            except (InvalidModelError, json.JSONDecodeError, KeyError, ValidationError, ValueError, IntegrityError, pika.exceptions.AMQPConnectionError) as e:
                self._handle_failure(request_id_interno, db_request, task_type_enum, e, work_item_id=work_item_id, parent_board_id=parent_board_id, project_id=project_id)
            except Exception as e:
                self._handle_failure(request_id_interno, db_request, task_type_enum, e, work_item_id=work_item_id, parent_board_id=parent_board_id, project_id=project_id)
        finally:
            self.close_resources()

    def _validate_parent_exists(self, parent_id: int, parent_type: TaskType) -> bool:
        ParentModel = self.parent_model_map.get(parent_type)
        if not ParentModel:
            return False
        return self.db.query(ParentModel.id).filter(ParentModel.id == parent_id).count() > 0

    def _get_original_parent_info(self, task_type: TaskType, artifact_id: int) -> Optional[Dict[str, Any]]:
        ArtifactModel = PARENT_MODEL_MAP.get(task_type)
        if not ArtifactModel:
            return None
        artifact = self.db.query(ArtifactModel).filter(ArtifactModel.id == artifact_id).first()
        if not artifact:
            return None
        parent_id: Optional[int] = getattr(artifact, 'parent', None)
        parent_type_str: Optional[str] = getattr(artifact, 'parent_type', None)
        project_id_uuid: Optional[UUID] = getattr(artifact, 'project_id', None)
        parent_type_enum: Optional[TaskType] = None
        if parent_type_str:
            try:
                parent_type_enum = TaskType(parent_type_str)
            except ValueError:
                pass
        if task_type == TaskType.EPIC:
             parent_id = None
             parent_type_enum = None
        return {"parent_id": parent_id, "parent_type": parent_type_enum, "project_id": project_id_uuid}

    def process_prompt_data(self, prompt_data: dict, type_test: Optional[str], language: str) -> dict:
        prompt_data_dict = prompt_data.copy()
        if 'user_input' in prompt_data_dict and '{user_input}' in prompt_data_dict.get('user', ''):
            prompt_data_dict['user'] = prompt_data_dict['user'].replace("{user_input}", str(prompt_data_dict['user_input']))
        replacement_type_test = type_test or ''
        for key in ['system', 'user', 'assistant']:
            if key in prompt_data_dict and isinstance(prompt_data_dict[key], str):
                prompt_data_dict[key] = prompt_data_dict[key].replace("{type_test}", replacement_type_test).replace("{language}", language)
        return prompt_data_dict

    def configure_llm_agent(self, agent: LLMAgent, config: dict):
        agent.chosen_llm = config.get("llm", agent.chosen_llm)
        model_to_set = config.get("model")
        if model_to_set:
            if agent.chosen_llm == "openai": agent.openai_model = model_to_set
            elif agent.chosen_llm == "gemini": agent.gemini_model = model_to_set
        agent.temperature = config.get("temperature", agent.temperature)
        agent.max_tokens = config.get("max_tokens", agent.max_tokens)
        agent.top_p = config.get("top_p", agent.top_p)

    def get_existing_items(self, db: Session, task_type: TaskType, parent: int, parent_type: Optional[TaskType] = None):
        ItemModel = PARENT_MODEL_MAP.get(task_type)
        
        if not ItemModel or not hasattr(ItemModel, 'parent'):
             logger.warning(f"[VERSIONING] ItemModel not found for task_type: {task_type}")
             return []
        
        # Query final - BUSCAR TODAS as features (ativas e inativas) para calcular versão
        query = db.query(ItemModel).filter(ItemModel.parent == parent)
        if parent_type and hasattr(ItemModel, 'parent_type'):
            query = query.filter(ItemModel.parent_type == parent_type.value)
        
        existing_items = query.all()
        logger.info(f"[VERSIONING] Found {len(existing_items)} existing items for parent {parent}")
        return existing_items

    def get_new_version(self, existing_items: list) -> int:
        if not existing_items:
            return 1
        
        versions = [item.version or 0 for item in existing_items]
        max_version = max(versions)
        new_version = max_version + 1
        logger.info(f"[VERSIONING] Calculated new version: {new_version} (max existing: {max_version})")
        return new_version

    def deactivate_existing_items(self, db: Session, items: list, task_type: TaskType):
        if not items:
            return
        
        now = datetime.now()
        for item in items:
            item.is_active = False
            item.updated_at = now
            if task_type == TaskType.TEST_CASE and hasattr(item, 'actions'):
                db.query(Action).filter(Action.test_case_id == item.id, Action.is_active == True).update({"is_active": False})
        
        db.commit()
        logger.info(f"[VERSIONING] Deactivated {len(items)} existing items")
    
    def update_request_status(self, request_id: str, status: Status, error_message: str = None):
        logger.info(f"Atualizando status para ReqID: {request_id} => {status.value}")
        try:
            db_request = self.db.query(Request).filter(Request.request_id == request_id).with_for_update().first()
            if db_request:
                db_request.status = status.value
                db_request.updated_at = datetime.now()
                if status == Status.COMPLETED:
                    db_request.processed_at = datetime.now()
                if status == Status.FAILED:
                    db_request.error_message = error_message or "Falha no processamento"
                self.db.commit()
                logger.info(f"Status atualizado e commitado para ReqID: {request_id}")
        except Exception as e:
            logger.error(f"Erro ao atualizar status para ReqID {request_id}: {e}", exc_info=True)
            self.db.rollback()

    def send_notification(self, **kwargs):
        notification_data = {k: v.value if isinstance(v, Status) else str(v) if isinstance(v, UUID) else v for k, v in kwargs.items()}
        notification_data["item_ids"] = notification_data.get("item_ids") or []
        logger.info(f"Enviando notificação ao RabbitMQ: {notification_data}")
        try:
            # Publica na fila de notificação principal
            self.producer.publish(notification_data, settings.RABBITMQ_PREPROCESS_NOTIFICATION_QUEUE)
            logger.info(f"Notificação enviada para ReqID: {kwargs.get('request_id')}")

            # Publica na nova fila de status de conclusão
            status_message = {
                "request_id": kwargs.get('request_id'),
                "status": kwargs.get('status')
            }
            self.producer.publish(status_message, settings.RABBITMQ_GENERATION_STATUS_QUEUE)
            logger.info(f"Notificação de status enviada para a fila de conclusão para ReqID: {kwargs.get('request_id')}")

        except Exception as e:
            logger.error(f"Falha CRÍTICA ao enviar notificação para ReqID {kwargs.get('request_id')}: {e}", exc_info=True)

    def _handle_failure(self, request_id: str, db_request: Optional[Request], task_type: TaskType, error: Exception, **kwargs):
        error_message = f"Falha no processamento: {error.__class__.__name__}: {str(error)[:500]}"
        logger.error(f"{error_message} para ReqID: {request_id}", exc_info=True)
        self.db.rollback()
        self.update_request_status(request_id, Status.FAILED, error_message)

        # Garantir que project_id seja obtido do db_request se não for passado em kwargs
        project_id = kwargs.get("project_id")
        if project_id is None and db_request:
            project_id = db_request.project_id

        # Remover project_id dos kwargs para evitar conflito
        notification_kwargs = {k: v for k, v in kwargs.items() if k != 'project_id'}
        
        self.send_notification(
            request_id=request_id,
            project_id=project_id,
            parent=db_request.parent if db_request else None,
            parent_type=db_request.parent_type if db_request and hasattr(db_request, 'parent_type') else None,
            task_type=task_type.value,
            status=Status.FAILED,
            error_message=error_message,
            **notification_kwargs
        )

    def _handle_initial_error(self, request_id: str, error_message: str):
         logger.error(f"Erro inicial para ReqID {request_id}: {error_message}")
         try:
             producer_task = rabbitmq.RabbitMQProducer()
             producer_task.publish({"request_id": request_id, "status": Status.FAILED.value, "error_message": error_message}, settings.RABBITMQ_PREPROCESS_NOTIFICATION_QUEUE)
         finally:
             if 'producer_task' in locals(): producer_task.close()

    def _handle_processing_error(self, db_request: Request, task_type: TaskType, error_message: str, project_id: Optional[UUID]):
         self._handle_failure(db_request.request_id, db_request, task_type, ValueError(error_message), project_id=project_id)

    def close_resources(self):
        if self.db: self.db.close()
        if self.producer: self.producer.close()
