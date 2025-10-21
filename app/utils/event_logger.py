# preprocess_service/app/utils/event_logger.py
from sqlalchemy.orm import Session
from app.models import ProcessingEvent
from app.core.config import settings 
from app.utils.logger import setup_logger
from typing import Dict, List, Any, Optional

logger = setup_logger(__name__)


def log_processing_event(
    db: Session,
    request_id: str,
    event_type: str,
    event_data: Optional[Dict[str, Any]] = None,
    related_artifact_type: Optional[str] = None,
    related_artifact_id: Optional[int] = None,
):
    """
    Registra um evento de processamento na tabela processing_events.
    """

    try:
        event = ProcessingEvent(
            request_id=request_id,
            related_artifact_type=related_artifact_type,
            related_artifact_id=related_artifact_id,
            event_type=event_type,
            event_data=event_data if event_data is not None else {}
        )
        db.add(event)
        logger.debug(f"Evento de processamento registrado: ReqID={request_id}, Tipo={event_type}, Artifact={related_artifact_type}:{related_artifact_id}")
    except Exception as e:
        logger.error(
            f"Falha ao registrar evento de processamento: ReqID={request_id}, Tipo={event_type}. Erro: {e}",
            exc_info=True
        )
