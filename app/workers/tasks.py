# preprocess_service/app/workers/tasks.py

from app.celery_app import celery_app
from app.utils.logger import setup_logger
from app.database import SessionLocal 
from app.models import Status, EpicEnrichmentStatus, Epic
from .detection_logic import process_document_for_epic_detection 
from .enrichment_logic import process_epic_enrichment_phase_logic
from .orchestration_logic import process_orchestration_logic
from typing import List, Optional, Dict, Any

logger = setup_logger(__name__)

def _notify_catastrophic_task_failure(request_id: str, task_name: str, exception_str: str):
    from app.workers.detection_logic import _send_catastrophic_failure_notification_detection as send_failure_notification
    try:
        with SessionLocal() as db:
            from app.workers.detection_logic import _update_request_status_detection as update_req_status 
            update_req_status(db, request_id, Status.FAILED, f"Catastrophic failure in Celery task {task_name}: {exception_str}")
            db.commit()
    except Exception as db_e:
        logger.error(f"Failed to update DB status after catastrophic task failure for {request_id}: {db_e}")
    send_failure_notification(request_id, f"Catastrophic failure in Celery task {task_name}: {exception_str}")


@celery_app.task(name="preprocess_service.detect_epics_from_document", bind=True, max_retries=2, default_retry_delay=60 * 1)
def detect_epics_from_document_task(
    self,
    request_id: str,
    team_project_id: int,
    project_id: str | None,
    text: str,
    language: str, 
    perform_anonymization: bool
):
    """
    Celery task to trigger Sub-Fase 1: Epic Detection.
    """
    logger.info(f"TASK detect_epics_from_document_task received for request_id: {request_id}")
    logger.info(f"Task ... perform_anonymization: {perform_anonymization}")
    try:
        process_document_for_epic_detection(
            request_id=request_id,
            project_id_int=team_project_id,
            project_id_str=project_id,
            text=text,
            language=language,
            use_anonymization=perform_anonymization
        )
        logger.info(f"TASK detect_epics_from_document_task: logic execution finished for request_id: {request_id}")
    except Exception as e:
        logger.error(f"TASK detect_epics_from_document_task FAILED UNEXPECTEDLY for request_id {request_id}: {e}", exc_info=True)
        try:
            _notify_catastrophic_task_failure(request_id, self.name, str(e))
            raise self.retry(exc=e)
        except self.MaxRetriesExceededError:
            logger.error(f"Max retries exceeded for detect_epics_from_document_task request_id {request_id}.")


@celery_app.task(name="preprocess_service.enrich_detected_epics", bind=True, max_retries=2, default_retry_delay=60 * 3)
def enrich_detected_epics_task(
    self,
    request_id: str,
    detected_epic_ids: List[int],
    language: str,
    perform_anonymization: bool
):
    """
    Celery task to trigger Sub-Fase 2: Enriching detected epics.
    """
    logger.info(
        f"TASK enrich_detected_epics_task received for request_id: {request_id} with "
        f"{len(detected_epic_ids)} epic(s) for language {language}, "
        f"perform_anonymization: {perform_anonymization}."
    )

    if not detected_epic_ids:
        logger.warning(f"No epic IDs provided for enrichment for request_id: {request_id}. Finalizing.")
        with SessionLocal() as db:
            from app.workers.detection_logic import _update_request_status_detection as update_req_status
            from app.workers.enrichment_logic import _send_final_notification as send_notification_final
            update_req_status(db, request_id, Status.COMPLETED, "No epics were detected for enrichment.")
            db.commit()
        send_notification_final(request_id, Status.COMPLETED.value, [], "No epics were detected for enrichment.")
        return

    try:
        process_epic_enrichment_phase_logic(
            request_id=request_id,
            detected_epic_ids=detected_epic_ids,
            language=language,
            use_anonymization=perform_anonymization
        )
        logger.info(f"TASK enrich_detected_epics_task: logic execution finished for request_id: {request_id}")
    except Exception as e:
        logger.error(f"TASK enrich_detected_epics_task FAILED UNEXPECTEDLY for request_id {request_id}: {e}", exc_info=True)
        try:
            _notify_catastrophic_task_failure(request_id, self.name, str(e))
            raise self.retry(exc=e)
        except self.MaxRetriesExceededError:
            logger.error(f"Max retries exceeded for enrich_detected_epics_task request_id {request_id}.")


@celery_app.task(name="preprocess_service.generate_children_artifacts", bind=True, max_retries=3, default_retry_delay=60 * 2)
def generate_children_artifacts_task(
    self,
    request_id: str,
    project_id: str,
    parent_artifact_type: str,
    parent_artifact_ids: List[int],
    child_artifact_type_to_generate: str,
    language: str,
    use_anonymization: bool
):
    """
    Celery task to trigger Fase 3: Orchestration for hierarchical artifact generation.
    """
    logger.info(
        f"TASK generate_children_artifacts_task received for request_id: {request_id}, "
        f"parent_type: {parent_artifact_type}, child_type: {child_artifact_type_to_generate}, "
        f"parent_count: {len(parent_artifact_ids)}"
    )
    
    try:
        process_orchestration_logic(
            request_id=request_id,
            project_id=project_id,
            parent_artifact_type=parent_artifact_type,
            parent_artifact_ids=parent_artifact_ids,
            child_artifact_type_to_generate=child_artifact_type_to_generate,
            language=language,
            use_anonymization=use_anonymization
        )
        logger.info(f"TASK generate_children_artifacts_task: logic execution finished for request_id: {request_id}")
    except Exception as e:
        logger.error(f"TASK generate_children_artifacts_task FAILED UNEXPECTEDLY for request_id {request_id}: {e}", exc_info=True)
        try:
            _notify_catastrophic_task_failure(request_id, self.name, str(e))
            raise self.retry(exc=e)
        except self.MaxRetriesExceededError:
            logger.error(f"Max retries exceeded for generate_children_artifacts_task request_id {request_id}.")


@celery_app.task(name="preprocess_service.deduplicate_artifacts", bind=True, max_retries=3, default_retry_delay=60 * 2)
def deduplicate_artifacts_task(
    self,
    request_id: str,
    artifact_type: str,
    artifact_ids: List[int],
    language: str = "pt"
):
    """
    Task para processar desduplicação de artefatos.
    
    Args:
        request_id: ID da requisição de processamento
        artifact_type: Tipo de artefato (epic, feature, user_story, task, test_case)
        artifact_ids: Lista de IDs dos artefatos a serem verificados
        language: Idioma para processamento
    """
    try:
        from app.workers.deduplication_logic import process_deduplication_task
        
        logger.info(f"[DEDUPLICATION_TASK] Starting deduplication for {len(artifact_ids)} {artifact_type}s")
        
        result = process_deduplication_task(
            request_id=request_id,
            artifact_type=artifact_type,
            artifact_ids=artifact_ids,
            language=language
        )
        
        logger.info(f"[DEDUPLICATION_TASK] Completed with result: {result}")
        return result
        
    except Exception as e:
        logger.error(f"[DEDUPLICATION_TASK] Error: {e}", exc_info=True)
        
        # Retry logic
        if self.request.retries < self.max_retries:
            logger.info(f"[DEDUPLICATION_TASK] Retrying... Attempt {self.request.retries + 1}/{self.max_retries}")
            raise self.retry(countdown=self.default_retry_delay, exc=e)
        else:
            logger.error(f"[DEDUPLICATION_TASK] Max retries exceeded. Task failed.")
            raise

# --- NOVAS TAREFAS DE GERAÇÃO DA API_PYTHON_V2.2 ---

from typing import Optional, Dict, Any
from app.workers.processors.creation import WorkItemCreator
from app.workers.processors.reprocessing import WorkItemReprocessor
from app.models import Status, Request

def _handle_task_exception(request_id: str, task_type_str: Optional[str], exception: Exception):
    logger.error(f"Erro EXCEPCIONAL não tratado na task para ReqID {request_id}: {exception}", exc_info=True)
    error_message = f"Erro na task Celery: {exception.__class__.__name__}: {str(exception)[:200]}"
    try:
        with SessionLocal() as db_fail_safe:
            req = db_fail_safe.query(Request).filter(Request.request_id == request_id).first()
            if req:
                if req.status != Status.COMPLETED.value:
                    req.status = Status.FAILED.value
                    req.error_message = error_message
                    db_fail_safe.commit()
    except Exception as db_exc:
        logger.error(f"Erro ao tentar atualizar status no DB via task exception handler para ReqID {request_id}: {db_exc}")

@celery_app.task(name="ingestor.process_message_task", bind=True)
def process_message_task(
    self,
    request_id_interno: str,
    task_type: str,
    prompt_data: Dict[str, Any],
    parent_type: str,
    language: Optional[str] = "português",
    llm_config: Optional[Dict[str, Any]] = None,
    work_item_id: Optional[str] = None,
    parent_board_id: Optional[str] = None,
    type_test: Optional[str] = None,
    platform: str = None
):
    logger.info(f"Processando tarefa {task_type} para request {request_id_interno}")
    
    try:
        creator = WorkItemCreator()
        creator.process(
            request_id_interno=request_id_interno,
            task_type=task_type,
            prompt_data=prompt_data,
            parent_type_str=parent_type,
            language=language,
            llm_config=llm_config,
            work_item_id=work_item_id,
            parent_board_id=parent_board_id,
            type_test=type_test,
            project_id_str=None,
            artifact_id=None,
            platform=platform
        )
    except Exception as task_exc:
        logger.error(f"Erro na tarefa worker: {task_exc}")
        _handle_task_exception(request_id_interno, task_type, task_exc)

@celery_app.task(name="ingestor.reprocess_work_item_task", bind=True)
def reprocess_work_item_task(
    self,
    request_id_interno: str,
    artifact_type: str,
    artifact_id: int,
    prompt_data: Dict[str, Any],
    language: Optional[str] = "português",
    llm_config: Optional[Dict[str, Any]] = None,
    work_item_id: Optional[str] = None,
    parent_board_id: Optional[str] = None,
    type_test: Optional[str] = None,
    platform: str = None
):
    try:
        reprocessor = WorkItemReprocessor()
        reprocessor.process(
            request_id_interno=request_id_interno,
            task_type=artifact_type,
            prompt_data=prompt_data,
            language=language,
            llm_config=llm_config,
            work_item_id=work_item_id,
            parent_board_id=parent_board_id,
            type_test=type_test,
            artifact_id=artifact_id,
            project_id_str=None,
            parent_type_str=None,
            platform=platform
        )
    except Exception as task_exc:
        _handle_task_exception(request_id_interno, artifact_type, task_exc)

@celery_app.task(name="ingestor.process_independent_creation_task", bind=True)
def process_independent_creation_task(
    self,
    request_id_interno: str,
    project_id: str,
    parent: Optional[int],
    task_type: str,
    prompt_data: Dict[str, Any],
    parent_type: Optional[str] = None,
    language: Optional[str] = "português",
    llm_config: Optional[Dict[str, Any]] = None,
    work_item_id: Optional[str] = None,
    parent_board_id: Optional[str] = None,
    type_test: Optional[str] = None,
    platform: str = None
):
    try:
        creator = WorkItemCreator()
        creator.process(
            request_id_interno=request_id_interno,
            project_id_str=project_id,
            task_type=task_type,
            prompt_data=prompt_data,
            parent_type_str=parent_type,
            language=language,
            llm_config=llm_config,
            work_item_id=work_item_id,
            parent_board_id=parent_board_id,
            type_test=type_test,
            artifact_id=None,
            platform=platform
        )
    except Exception as task_exc:
        _handle_task_exception(request_id_interno, task_type, task_exc)
