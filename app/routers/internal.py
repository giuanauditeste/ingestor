from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from typing import List
from app.database import SessionLocal
from app.models import Epic
from app.schemas import EpicResponseSchema  # Supondo que exista um schema de resposta

router = APIRouter()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

@router.get("/epics", response_model=List[EpicResponseSchema])
def get_epics_by_ids(
    ids: List[int] = Query(...),
    db: Session = Depends(get_db)
):
    """
    Fetches details for multiple Epics by their IDs.
    Used for internal service-to-service communication.
    """
    if not ids:
        return []
    
    epics = db.query(Epic).filter(Epic.id.in_(ids)).all()
    return epics 