# preprocess_service/app/routers/trigger.py

from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks
from sqlalchemy.orm import Session
from typing import List, Optional
from app.database import SessionLocal
from app.models import Request, Status, TaskType
from app.schemas import (
    PreprocessTriggerRequest, 
    PreprocessTriggerResponse,
    OrchestrationTriggerRequest,
    OrchestrationTriggerResponse,
    JobStatusResponse,
    DeduplicationRequest,
    DeduplicationResponse
)
from app.workers.tasks import detect_epics_from_document_task, generate_children_artifacts_task
from app.utils.rabbitmq import RabbitMQProducer
from app.core.config import settings
from app.utils.logger import setup_logger
from app.utils.rate_limiter import rate_limit
from app.utils.auth import get_current_user
from datetime import datetime, timezone
import uuid
# Removed non-existent imports

router = APIRouter()
logger = setup_logger(__name__)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

@router.post(
    "/preprocess",
    response_model=PreprocessTriggerResponse,
    summary="Trigger preprocessing pipeline",
    description="Initiates the complete preprocessing pipeline (detection + enrichment) for a given text."
)
@rate_limit(max_requests=10, window_seconds=60)
async def trigger_preprocessing(
    request: PreprocessTriggerRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """
    Triggers the complete preprocessing pipeline.
    """
    logger.info(f"Received preprocessing trigger request for project_id: {request.team_project_id}")
    
    # Generate unique request ID
    request_id = str(uuid.uuid4())
    
    try:
        # Create a unified request record
        db_request = Request(
            request_id=request_id,
            parent=0,  # Para pré-processamento, parent é 0 (não aplicável)
            project_id=request.project_id,
            status=Status.PENDING.value,
            platform=request.platform,
            task_type="epic_detection_and_enrichment" # Define o tipo de tarefa
        )
        db.add(db_request)
        
        # Commit to the database FIRST to ensure the request exists
        db.commit()
        db.refresh(db_request)
        
        # Trigger the detection task AFTER the request is persisted
        detect_epics_from_document_task.delay(
            request_id=request_id,
            team_project_id=request.team_project_id,
            project_id=request.project_id,
            text=request.text,
            language=request.language,
            perform_anonymization=request.perform_anonymization
        )
        
        logger.info(f"Created Request with ID: {request_id} and triggered detection task.")
        
        return PreprocessTriggerResponse(
            request_id=request_id,
            status="triggered",
            message="Preprocessing pipeline initiated successfully"
        )
        
    except Exception as e:
        logger.error(f"Error triggering preprocessing: {e}", exc_info=True)
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to trigger preprocessing: {str(e)}"
        )

@router.post(
    "/orchestrate",
    response_model=OrchestrationTriggerResponse,
    summary="Trigger hierarchical artifact generation",
    description="Initiates the generation of child artifacts from parent artifacts."
)
@rate_limit(max_requests=20, window_seconds=60)
async def trigger_orchestration(
    request: OrchestrationTriggerRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """
    Triggers the hierarchical artifact generation (Fase 3).
    """
    logger.info(
        f"Received orchestration trigger request for {request.parent_artifact_type} -> {request.child_artifact_type_to_generate}"
    )
    
    # Generate unique request ID for orchestration
    request_id = str(uuid.uuid4())
    
    try:
        # Create a unified request record for orchestration
        db_request = Request(
            request_id=request_id,
            project_id=request.project_id,
            status=Status.PENDING.value,
            created_by=current_user.get("user_id"),
            language=request.language,
            use_anonymization=request.use_anonymization,
            parent_type=request.parent_artifact_type,
            task_type=f"generate_{request.child_artifact_type_to_generate}" # Define o tipo de tarefa
        )
        db.add(db_request)
        
        # Trigger the orchestration task
        generate_children_artifacts_task.delay(
            request_id=request_id,
            project_id=request.project_id,
            parent_artifact_type=request.parent_artifact_type,
            parent_artifact_ids=request.parent_artifact_ids,
            child_artifact_type_to_generate=request.child_artifact_type_to_generate,
            language=request.language,
            use_anonymization=request.use_anonymization
        )
        
        # Commit to the database only after the task has been successfully queued
        db.commit()
        db.refresh(db_request)
        
        logger.info(f"Created orchestration Request with ID: {request_id} and triggered orchestration task.")
        
        return OrchestrationTriggerResponse(
            request_id=request_id,
            status="triggered",
            message="Hierarchical artifact generation initiated successfully"
        )
        
    except Exception as e:
        logger.error(f"Error triggering orchestration: {e}", exc_info=True)
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to trigger orchestration: {str(e)}"
        )

@router.get(
    "/status/{request_id}",
    response_model=JobStatusResponse,
    summary="Get processing status",
    description="Retrieves the current status of any processing request (job)."
)
async def get_processing_status(
    request_id: str,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """
    Get the status of a preprocessing request.
    """
    logger.info(f"Status request for request_id: {request_id}")
    
    try:
        db_request = db.query(Request).filter(
            Request.request_id == request_id
        ).first()
        
        if not db_request:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Request not found"
            )
        
        # O Pydantic se encarrega de mapear os campos do modelo para o schema
        return db_request
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting status for {request_id}: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get status: {str(e)}"
        )

@router.post(
    "/trigger-via-queue",
    response_model=PreprocessTriggerResponse,
    summary="Trigger preprocessing via RabbitMQ",
    description="Sends a message to RabbitMQ to trigger preprocessing (alternative to direct trigger)."
)
@rate_limit(max_requests=5, window_seconds=60)
async def trigger_preprocessing_via_queue(
    request: PreprocessTriggerRequest,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """
    Triggers preprocessing by sending a message to RabbitMQ queue.
    """
    logger.info(f"Received queue-based preprocessing trigger for project_id: {request.team_project_id}")
    
    # Generate unique request ID
    request_id = str(uuid.uuid4())
    
    try:
        # Create a unified request record
        db_request = Request(
            request_id=request_id,
            parent=0,  # Para pré-processamento, parent é 0 (não aplicável)
            project_id=request.project_id,
            status=Status.PENDING.value,
            platform=request.platform,
            task_type="epic_detection_via_queue" # Define o tipo de tarefa
        )
        db.add(db_request)
        
        # Send message to RabbitMQ
        producer = RabbitMQProducer()
        message = {
            "request_id": request_id,
            "team_project_id": request.team_project_id,
            "project_id": request.project_id,
            "text": request.text,
            "language": request.language,
            "perform_anonymization": request.perform_anonymization
        }
        
        producer.publish(message, settings.RABBITMQ_PREPROCESS_TRIGGER_QUEUE)
        producer.close()
        
        # Commit to the database only after the message has been successfully published
        db.commit()
        db.refresh(db_request)
        
        logger.info(f"Sent preprocessing message to queue for request_id: {request_id}")
        
        return PreprocessTriggerResponse(
            request_id=request_id,
            status="queued",
            message="Preprocessing request queued successfully"
        )
        
    except Exception as e:
        logger.error(f"Error triggering preprocessing via queue: {e}", exc_info=True)
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to trigger preprocessing via queue: {str(e)}"
        ) 

@router.post("/deduplicate", response_model=DeduplicationResponse)
@rate_limit(max_requests=5, window_seconds=60)
async def trigger_deduplication(
    request: DeduplicationRequest,
    current_user: dict = Depends(get_current_user)
):
    """
    Dispara desduplicação de artefatos.
    
    Args:
        request: Dados da requisição de desduplicação
        current_user: Usuário autenticado
        
    Returns:
        Resposta com status da desduplicação
    """
    try:
        # Verificação básica de autenticação (sem sistema de permissões complexo)
        if not current_user:
            raise HTTPException(
                status_code=401,
                detail="Usuário não autenticado"
            )
        
        # Validar tipo de artefato
        valid_artifact_types = ["epic", "feature", "user_story", "task", "test_case"]
        if request.artifact_type not in valid_artifact_types:
            raise HTTPException(
                status_code=400,
                detail=f"Tipo de artefato inválido. Tipos válidos: {valid_artifact_types}"
            )
        
        # Validar lista de IDs
        if not request.artifact_ids or len(request.artifact_ids) < 2:
            raise HTTPException(
                status_code=400,
                detail="É necessário pelo menos 2 artefatos para desduplicação"
            )
        
        # Disparar task de desduplicação
        from app.workers.tasks import deduplicate_artifacts_task
        
        task = deduplicate_artifacts_task.delay(
            request_id=str(uuid.uuid4()),
            artifact_type=request.artifact_type,
            artifact_ids=request.artifact_ids,
            language=request.language
        )
        
        logger.info(f"[DEDUPLICATION_TRIGGER] Task dispatched: {task.id}")
        
        return DeduplicationResponse(
            status="dispatched",
            task_id=task.id,
            message=f"Desduplicação iniciada para {len(request.artifact_ids)} {request.artifact_type}s",
            artifact_type=request.artifact_type,
            artifact_count=len(request.artifact_ids)
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"[DEDUPLICATION_TRIGGER] Error: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail="Erro interno ao disparar desduplicação"
        ) 