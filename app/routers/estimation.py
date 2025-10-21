from fastapi import APIRouter, Depends, HTTPException, status
from app.schemas import EstimateRequest, EstimateResponse
from app.utils.estimators import get_estimates
from app.core.config import Settings, get_settings
from app.utils.logger import setup_logger

router = APIRouter()
logger = setup_logger(__name__)

@router.post(
    "/estimate",
    response_model=EstimateResponse,
    summary="Estimate processing metrics",
    description="Provides an estimation of tokens, chunks, and LLM costs for processing the given text."
)
async def estimate_processing(
    request: EstimateRequest,
    settings: Settings = Depends(get_settings)
):
    """
    Receives text and project ID, returns estimations.
    """
    logger.info(f"Received estimation request for project_id: {request.project_id}")
    try:
        estimates = get_estimates(request.text, settings)
        logger.info(f"Estimation successful: {estimates}")
        return EstimateResponse(**estimates)
    except Exception as e:
        logger.error(f"Error during estimation: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to calculate estimates: {str(e)}"
        )
