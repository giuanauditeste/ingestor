from fastapi import APIRouter, HTTPException, Depends, status
from app.schemas import GenerationRequest, GenerationResponse, IndependentCreationRequest, JobStatusResponse, LLMConfig, ReprocessRequest
from app.database import get_db
from sqlalchemy.orm import Session
from app.models import Request, TaskType, Status, Epic, Feature, UserStory, Task, TestCase, WBS, Bug, Issue, PBI
import uuid
from app.workers.tasks import process_message_task, reprocess_work_item_task, process_independent_creation_task
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError
import logging
from uuid import UUID
from app.utils.prompt_utils import get_prompt_data_for_task, build_context_for_artifact_generation
from app.utils.logger import setup_logger

router = APIRouter()
logger = setup_logger(__name__)

MODEL_MAP = {
    TaskType.EPIC: Epic,
    TaskType.FEATURE: Feature,
    TaskType.USER_STORY: UserStory,
    TaskType.TASK: Task,
    TaskType.TEST_CASE: TestCase,
    TaskType.WBS: WBS,
    TaskType.BUG: Bug,
    TaskType.ISSUE: Issue,
    TaskType.PBI: PBI
}

@router.post("/generate/", response_model=GenerationResponse, status_code=status.HTTP_201_CREATED)
async def generate(request: GenerationRequest, db: Session = Depends(get_db)):
    logger.info(f"Requisição POST /generate/ recebida. Task Type: {request.task_type}, Parent ID: {request.parent}")
    try:
        project_id = None
        if request.project_id:
            try:
                project_id = UUID(request.project_id)
            except ValueError:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Project ID inválido (formato UUID esperado): {request.project_id}")
        
        db_request = Request(
            request_id=str(uuid.uuid4()),
            parent=request.parent,  # Já é int, não precisa converter
            parent_type=request.parent_type.value,
            task_type=request.task_type.value,
            status=Status.PENDING.value,
            project_id=project_id,
            platform=request.platform
        )
        db.add(db_request)
        db.commit()
        db.refresh(db_request)

        llm_config = request.llm_config or LLMConfig()

        # Construir contexto inteligente
        user_input = build_context_for_artifact_generation(
            parent_artifact_id=request.parent,
            parent_type=request.parent_type.value,
            task_type=request.task_type.value,
            db=db,
            user_input=request.user_input,
            contexto_extra=request.contexto_extra
        )
        
        # Buscar prompts do banco de dados
        format_args = {
            "user_input": user_input,
            "contexto_extra": request.contexto_extra,
            "type_test": request.type_test
        }
        
        prompt_data = get_prompt_data_for_task(
            db=db,
            template_artifact_type=request.task_type.value,
            language=request.language,
            format_args=format_args
        )

        task_args = {
            "request_id_interno": db_request.request_id,
            "task_type": request.task_type.value,
            "prompt_data": prompt_data,
            "llm_config": llm_config.model_dump(),
            "parent_type": request.parent_type.value,
            "language": request.language,
            "work_item_id": request.work_item_id,
            "parent_board_id": request.parent_board_id,
            "type_test": request.type_test,
            "platform": request.platform
        }

        process_message_task.delay(**task_args)

        return GenerationResponse(
            request_id=db_request.request_id,
            response={"status": "queued"}
        )
    except ValidationError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Erro de validação: {e}")
    except IntegrityError as e:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Erro de integridade: {e}")
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Erro interno ao processar requisição: {str(e)}")

@router.get("/status/{request_id}", response_model=JobStatusResponse)
async def get_status(request_id: str, db: Session = Depends(get_db)):
    db_req = db.query(Request).filter(Request.request_id == request_id).first()
    if not db_req:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Request not found")
    return JobStatusResponse(
        request_id=db_req.request_id,
        task_type=db_req.task_type,
        status=db_req.status,
        parent=db_req.parent,
        parent_type=db_req.parent_type,
        artifact_type=db_req.artifact_type,
        artifact_id=db_req.artifact_id,
        project_id=str(db_req.project_id) if db_req.project_id else None,
        platform=db_req.platform,
        created_at=db_req.created_at,
        processed_at=db_req.processed_at,
        error_message=db_req.error_message,
        updated_at=db_req.updated_at
    )

@router.post("/reprocess/{artifact_type}/{artifact_id}", response_model=GenerationResponse, status_code=status.HTTP_202_ACCEPTED)
async def reprocess(artifact_type: str, artifact_id: int, request: ReprocessRequest, db: Session = Depends(get_db)):
    try:
        task_type_enum = TaskType(artifact_type)
    except ValueError:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Tipo de artefato inválido: {artifact_type}")

    model = MODEL_MAP.get(task_type_enum)
    if not model:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Tipo de artefato não suportado: {artifact_type}")

    existing_artifact = db.query(model).filter(model.id == artifact_id).first()
    if not existing_artifact:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Artefato {artifact_type} com ID {artifact_id} não encontrado")

    if existing_artifact.platform and existing_artifact.platform != request.platform:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="O valor de platform não pode ser alterado no reprocessamento.")

    parent_id = getattr(existing_artifact, 'parent', getattr(existing_artifact, 'team_project_id', None))
    
    request_id = str(uuid.uuid4())
    try:
        db_request = Request(
            request_id=request_id,
            task_type=task_type_enum.value,
            status=Status.PENDING.value,
            parent=str(parent_id) if parent_id is not None else None,
            artifact_type=artifact_type,
            artifact_id=artifact_id,
            platform=request.platform
        )
        db.add(db_request)
        db.commit()
        db.refresh(db_request)
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Erro ao salvar requisição no banco de dados.")

    # Construir contexto inteligente
    user_input = build_context_for_artifact_generation(
        parent_artifact_id=artifact_id,
        parent_type=artifact_type,
        task_type=artifact_type,
        db=db,
        user_input=request.user_input,
        contexto_extra=request.contexto_extra
    )
    
    # Buscar prompts do banco de dados
    format_args = {
        "user_input": user_input,
        "contexto_extra": request.contexto_extra,
        "type_test": request.type_test
    }
    
    prompt_data = get_prompt_data_for_task(
        db=db,
        template_artifact_type=artifact_type,
        language=request.language,
        format_args=format_args
    )

    task_args = {
        "request_id_interno": request_id,
        "artifact_type": artifact_type,
        "artifact_id": artifact_id,
        "prompt_data": prompt_data,
        "llm_config": request.llm_config.model_dump() if request.llm_config else None,
        "language": request.language,
        "work_item_id": request.work_item_id,
        "parent_board_id": request.parent_board_id,
        "type_test": request.type_test,
        "platform": request.platform
    }
    reprocess_work_item_task.delay(**task_args)
    return GenerationResponse(request_id=request_id, response={"status": "queued"})

@router.post("/independent/", response_model=GenerationResponse, status_code=status.HTTP_201_CREATED)
async def create_independent(request: IndependentCreationRequest, db: Session = Depends(get_db)):
    request_id_interno = str(uuid.uuid4())
    try:
        db_request = Request(
            request_id=request_id_interno,
            project_id=request.project_id,
            parent=str(request.parent) if request.parent is not None else None,
            parent_type=request.parent_type.value if request.parent_type else None,
            task_type=request.task_type.value,
            status=Status.PENDING.value,
            platform=request.platform
        )
        db.add(db_request)
        db.commit()
        db.refresh(db_request)
    except IntegrityError as e:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Erro de integridade: {e}")
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Erro interno ao salvar requisição: {str(e)}")

    llm_config = request.llm_config or LLMConfig()
    
    # Construir contexto inteligente
    user_input = build_context_for_artifact_generation(
        parent_artifact_id=request.parent or 0,
        parent_type=request.parent_type.value if request.parent_type else "independent",
        task_type=request.task_type.value,
        db=db,
        user_input=request.user_input,
        contexto_extra=request.contexto_extra
    )
    
    # Buscar prompts do banco de dados
    format_args = {
        "user_input": user_input,
        "contexto_extra": request.contexto_extra,
        "type_test": request.type_test
    }
    
    prompt_data = get_prompt_data_for_task(
        db=db,
        template_artifact_type=request.task_type.value,
        language=request.language,
        format_args=format_args
    )
    
    task_args = {
        "request_id_interno": request_id_interno,
        "project_id": str(request.project_id),
        "parent": request.parent,
        "parent_type": request.parent_type.value if request.parent_type else None,
        "task_type": request.task_type.value,
        "prompt_data": prompt_data,
        "llm_config": llm_config.model_dump() if request.llm_config else None,
        "language": request.language,
        "work_item_id": request.work_item_id,
        "parent_board_id": request.parent_board_id,
        "type_test": request.type_test,
        "platform": request.platform
    }
    process_independent_creation_task.delay(**task_args)
    return GenerationResponse(request_id=request_id_interno, response={"status": "queued"})
