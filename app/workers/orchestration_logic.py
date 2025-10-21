# preprocess_service/app/workers/orchestration_logic.py

import httpx
import asyncio
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError
from app.database import SessionLocal
from app.models import (
    Request, DocumentChunk, Epic, ArtifactChunk,
    Status, TaskType, ProcessingEvent
)
from app.core.config import settings
from app.utils.rabbitmq import RabbitMQProducer
from app.utils.logger import setup_logger
from app.utils.prompts import get_prompt_data_for_task
from app.utils.estimators import estimate_tokens
from app.utils.anonymizer import anonymize_text
from app.utils.event_logger import log_processing_event
from app.utils.circuit_breaker import CircuitBreaker

import uuid
from datetime import datetime, timezone
import traceback
import json

logger = setup_logger(__name__)

# Circuit breaker para chamadas à API principal
api_main_circuit_breaker = CircuitBreaker(
    failure_threshold=5,
    recovery_timeout=60,
    expected_exception=httpx.RequestError
)

def _update_request_status_orchestration(db: Session, request_id: str, status: Status, error_message: str | None = None):
    """Atualiza o status da requisição de pré-processamento."""
    try:
        req = db.query(Request).filter(Request.request_id == request_id).with_for_update().first()
        if req:
            req.status = status.value
            req.error_message = error_message
            req.updated_at = datetime.now(timezone.utc)
            logger.info(f"[ORCHESTRATION] Request {request_id} status set to {status.value}")
        else:
            logger.warning(f"[ORCHESTRATION] Request {request_id} not found for status update.")
    except Exception as e:
        logger.error(f"[ORCHESTRATION] Failed to set Request status for {request_id}: {e}", exc_info=True)
        raise

def _send_orchestration_notification(request_id: str, status: str, generated_requests: List[Dict[str, Any]], error_message: str | None = None):
    """Envia notificação sobre o status da orquestração."""
    producer = None
    try:
        producer = RabbitMQProducer()
        message = {
            "request_id": request_id,
            "status": status,
            "generated_requests": generated_requests,
            "error_message": error_message,
            "phase": "orchestration"
        }
        producer.publish(message=message, queue_name=settings.RABBITMQ_PREPROCESS_NOTIFICATION_QUEUE)
        logger.info(f"[ORCHESTRATION] Orchestration notification sent for request_id {request_id}, status {status}")
    except Exception as e:
        logger.error(f"[ORCHESTRATION] Failed to send orchestration notification for {request_id}: {e}", exc_info=True)
    finally:
        if producer: producer.close()

def _get_chunks_for_artifact(db: Session, artifact_id: int, artifact_type: str, request_id: str, use_anonymized: bool = False) -> List[Dict[str, Any]]:
    """Obtém os chunks associados a um artefato específico."""
    try:
        chunk_query = db.query(DocumentChunk.id, DocumentChunk.chunk_text_original, DocumentChunk.chunk_text_anonymized, DocumentChunk.chunk_index)\
            .join(ArtifactChunk, ArtifactChunk.chunk_id == DocumentChunk.id)\
            .filter(ArtifactChunk.artifact_id == artifact_id,
                    ArtifactChunk.artifact_type == TaskType(artifact_type).value,
                    DocumentChunk.session_id == request_id)\
            .order_by(DocumentChunk.chunk_index)
        
        chunks = chunk_query.all()
        
        result = []
        for chunk in chunks:
            text_to_use = chunk.chunk_text_anonymized if use_anonymized and chunk.chunk_text_anonymized else chunk.chunk_text_original
            result.append({
                "id": chunk.id,
                "text": text_to_use,
                "index": chunk.chunk_index
            })
        
        logger.info(f"[ORCHESTRATION] Found {len(result)} chunks for {artifact_type} {artifact_id}")
        return result
    except Exception as e:
        logger.error(f"[ORCHESTRATION] Error getting chunks for {artifact_type} {artifact_id}: {e}", exc_info=True)
        return []

def _get_prompt_artifact_type(child_artifact_type: str) -> str:
    """
    Mapeia o tipo de artefato filho para o nome correto do prompt.
    """
    prompt_mapping = {
        "feature": "feature_context_analysis",
        "user_story": "user_story_context_analysis", 
        "task": "task_context_analysis",
        "test_case": "test_case_context_analysis"
    }
    return prompt_mapping.get(child_artifact_type, f"{child_artifact_type}_context_analysis")

def _format_tags_for_prompt(tags) -> str:
    """
    Formata tags para uso em prompts.
    """
    if not tags:
        return ""
    
    # Se tags é uma string JSON, converte para lista
    if isinstance(tags, str):
        try:
            import json
            tags = json.loads(tags)
        except:
            return tags
    
    if isinstance(tags, list):
        return ", ".join(tags)
    else:
        return str(tags)

def _prepare_context_for_child_generation(
    parent_artifact: Any,
    chunk_text: str,
    language: str,
    use_anonymization: bool
) -> str:
    """Prepara o contexto para geração de artefato filho."""
    try:
        # Construir contexto combinando informações do pai com o texto do chunk
        parent_context = f"Parent: {parent_artifact.title}\n"
        if hasattr(parent_artifact, 'description') and parent_artifact.description:
            parent_context += f"Description: {parent_artifact.description}\n"
        if hasattr(parent_artifact, 'tags') and parent_artifact.tags:
            # Handle tags as JSON (list or dict) or string
            if isinstance(parent_artifact.tags, list):
                tags_str = ', '.join(parent_artifact.tags)
            elif isinstance(parent_artifact.tags, dict):
                tags_str = ', '.join(str(v) for v in parent_artifact.tags.values())
            else:
                tags_str = str(parent_artifact.tags)
            parent_context += f"Tags: {tags_str}\n"
        
        # Combinar contexto do pai com o texto do chunk
        combined_context = f"{parent_context}\n---\nChunk Content:\n{chunk_text}"
        
        # Aplicar anonimização se necessário
        if use_anonymization:
            combined_context = anonymize_text(combined_context, language)
        
        return combined_context
    except Exception as e:
        logger.error(f"[ORCHESTRATION] Error preparing context: {e}", exc_info=True)
        return chunk_text

def _call_api_main_for_artifact_generation(
    project_id: str,
    task_type: str,
    parent_id: int,
    parent_type: str,
    prompt_data: Dict[str, str],
    language: str,
    work_item_id: Optional[str] = None,
    parent_board_id: Optional[str] = None
) -> Dict[str, Any]:
    """Chama a API principal para gerar um artefato filho."""
    
    @api_main_circuit_breaker
    def _make_api_call():
        with httpx.Client(timeout=30.0) as client:
            payload = {
                "project_id": project_id,
                "task_type": task_type,
                "parent": parent_id,
                "parent_type": parent_type,
                "prompt_data": prompt_data,
                "language": language,
                "work_item_id": work_item_id,
                "parent_board_id": parent_board_id
            }
            
            response = client.post(
                f"{settings.API_MAIN_BASE_URL}/generation/independent/",
                json=payload,
                headers={"Content-Type": "application/json"}
            )
            response.raise_for_status()
            return response.json()
    
    try:
        result = _make_api_call()
        logger.info(f"[ORCHESTRATION] Successfully called API main for {task_type} with parent {parent_type} {parent_id}")
        return result
    except Exception as e:
        logger.error(f"[ORCHESTRATION] Failed to call API main for {task_type}: {e}", exc_info=True)
        raise

def process_orchestration_logic(
    request_id: str,
    project_id: str,
    parent_artifact_type: str,
    parent_artifact_ids: List[int],
    child_artifact_type_to_generate: str,
    language: str,
    use_anonymization: bool,
    db_session: Optional[Session] = None
):
    """
    Lógica principal da Fase 3: Orquestração para geração de artefatos filhos.
    """
    logger.info(
        f"[ORCHESTRATION] Starting orchestration for request_id: {request_id}, "
        f"parent_type: {parent_artifact_type}, child_type: {child_artifact_type_to_generate}, "
        f"parent_count: {len(parent_artifact_ids)}"
    )
    
    generated_requests = []
    failed_requests = []
    
    # Usar sessão fornecida ou criar nova
    if db_session is None:
        db = SessionLocal()
        should_close_db = True
    else:
        db = db_session
        should_close_db = False
    
    try:
        # Verificar se a requisição existe
        req = db.query(Request).filter(Request.request_id == request_id).first()
        if not req:
            error_msg = f"Request {request_id} not found"
            logger.error(f"[ORCHESTRATION] {error_msg}")
            _send_orchestration_notification(request_id, "FAILED", [], error_msg)
            return None
        
        # Mapear tipos de artefatos para modelos
        artifact_model_map = {
            "epic": Epic,
            # Adicionar outros tipos conforme necessário
        }
        
        parent_model = artifact_model_map.get(parent_artifact_type.lower())
        if not parent_model:
            error_msg = f"Unsupported parent artifact type: {parent_artifact_type}"
            logger.error(f"[ORCHESTRATION] {error_msg}")
            _send_orchestration_notification(request_id, "FAILED", [], error_msg)
            return None
        
        # Processar cada artefato pai
        for parent_id in parent_artifact_ids:
            try:
                # Buscar o artefato pai
                parent_artifact = db.query(parent_model).filter(parent_model.id == parent_id).first()
                if not parent_artifact:
                    logger.warning(f"[ORCHESTRATION] Parent {parent_artifact_type} {parent_id} not found, skipping")
                    continue
                
                # Obter chunks associados ao artefato pai
                chunks = _get_chunks_for_artifact(db, parent_id, parent_artifact_type, request_id, use_anonymization)
                if not chunks:
                    logger.warning(f"[ORCHESTRATION] No chunks found for {parent_artifact_type} {parent_id}, skipping")
                    continue
                
                # Processar cada chunk
                for chunk in chunks:
                    try:
                        # Preparar contexto para geração
                        context_text = _prepare_context_for_child_generation(
                            parent_artifact, chunk["text"], language, use_anonymization
                        )
                        
                        # Obter prompts para o tipo de artefato filho
                        prompt_format_args = {
                            "epic_title": parent_artifact.title,
                            "epic_description": getattr(parent_artifact, 'description', ''),
                            "epic_tags": _format_tags_for_prompt(getattr(parent_artifact, 'tags', None)),
                            "chunk_text": context_text
                        }
                        
                        prompt_data = get_prompt_data_for_task(
                            db, _get_prompt_artifact_type(child_artifact_type_to_generate), language, prompt_format_args
                        )
                        
                        if not prompt_data:
                            logger.warning(f"[ORCHESTRATION] No prompt template found for {child_artifact_type_to_generate}")
                            continue
                        
                        # Verificar limite de tokens
                        full_prompt_text = prompt_data["system"] + prompt_data["user"]
                        prompt_tokens = estimate_tokens(full_prompt_text, settings.TOKENIZER_NAME)
                        
                        if prompt_tokens > settings.MAX_TOKENS_INPUT_ORCHESTRATION:
                            logger.warning(f"[ORCHESTRATION] Prompt too large ({prompt_tokens} tokens) for {child_artifact_type_to_generate}, truncating")
                            # Implementar truncamento se necessário
                        
                        # Chamar API principal
                        api_response = _call_api_main_for_artifact_generation(
                            project_id=project_id,
                            task_type=child_artifact_type_to_generate,
                            parent_id=parent_id,
                            parent_type=parent_artifact_type,
                            prompt_data=prompt_data,
                            language=language
                        )
                        
                        # Registrar sucesso
                        generated_request = {
                            "parent_id": parent_id,
                            "chunk_id": chunk["id"],
                            "child_type": child_artifact_type_to_generate,
                            "api_request_id": api_response.get("request_id"),
                            "status": "queued"
                        }
                        generated_requests.append(generated_request)
                        
                        # Log do evento
                        log_processing_event(
                            db, request_id, "orchestration_artifact_generated",
                            {
                                "parent_id": parent_id,
                                "chunk_id": chunk["id"],
                                "child_type": child_artifact_type_to_generate,
                                "api_request_id": api_response.get("request_id")
                            }
                        )
                        
                    except Exception as chunk_error:
                        logger.error(f"[ORCHESTRATION] Error processing chunk {chunk['id']} for {parent_artifact_type} {parent_id}: {chunk_error}", exc_info=True)
                        failed_requests.append({
                            "parent_id": parent_id,
                            "chunk_id": chunk["id"],
                            "error": str(chunk_error)
                        })
                
            except Exception as parent_error:
                logger.error(f"[ORCHESTRATION] Error processing parent {parent_artifact_type} {parent_id}: {parent_error}", exc_info=True)
                failed_requests.append({
                    "parent_id": parent_id,
                    "error": str(parent_error)
                })
        
        # Finalizar orquestração
        if failed_requests:
            status = "PARTIAL_SUCCESS" if generated_requests else "FAILED"
            error_msg = f"Some requests failed: {len(failed_requests)} failures"
        else:
            status = "SUCCESS"
            error_msg = None
        
        _update_request_status_orchestration(db, request_id, Status.COMPLETED)
        _send_orchestration_notification(request_id, status, generated_requests, error_msg)
        
        logger.info(f"[ORCHESTRATION] Orchestration completed for request_id {request_id}: {len(generated_requests)} successful, {len(failed_requests)} failed")
        
        # Retornar resultado para testes
        return {
            "status": status.lower(),
            "generated_requests": generated_requests,
            "failed_requests": failed_requests,
            "error_message": error_msg
        }
        
    except Exception as e:
        logger.error(f"[ORCHESTRATION] Critical error in orchestration for request_id {request_id}: {e}", exc_info=True)
        _update_request_status_orchestration(db, request_id, Status.FAILED, str(e))
        _send_orchestration_notification(request_id, "FAILED", [], str(e))
        raise
    finally:
        if should_close_db:
            db.close() 