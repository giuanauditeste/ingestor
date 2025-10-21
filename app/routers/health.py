# preprocess_service/app/routers/health.py

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import Dict, Any
from app.database import SessionLocal
from app.schemas import HealthResponse, CacheStatsResponse, CircuitBreakerStatsResponse
from app.utils.cache import cache_stats
from app.utils.circuit_breaker import CircuitBreaker
from app.utils.rabbitmq import RabbitMQProducer
from app.utils.logger import setup_logger
from app.core.config import settings
from datetime import datetime, timezone
import httpx
import asyncio

router = APIRouter()
logger = setup_logger(__name__)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

async def check_database(db: Session) -> Dict[str, Any]:
    """Check database connectivity."""
    try:
        # Simple query to test connection
        result = db.execute("SELECT 1")
        result.fetchone()
        return {"status": "healthy", "message": "Database connection successful"}
    except Exception as e:
        logger.error(f"Database health check failed: {e}")
        return {"status": "unhealthy", "message": f"Database connection failed: {str(e)}"}

async def check_redis() -> Dict[str, Any]:
    """Check Redis connectivity."""
    try:
        from app.utils.cache import redis_client
        redis_client.ping()
        return {"status": "healthy", "message": "Redis connection successful"}
    except Exception as e:
        logger.error(f"Redis health check failed: {e}")
        return {"status": "unhealthy", "message": f"Redis connection failed: {str(e)}"}

async def check_rabbitmq() -> Dict[str, Any]:
    """Check RabbitMQ connectivity."""
    try:
        producer = RabbitMQProducer()
        producer.close()
        return {"status": "healthy", "message": "RabbitMQ connection successful"}
    except Exception as e:
        logger.error(f"RabbitMQ health check failed: {e}")
        return {"status": "unhealthy", "message": f"RabbitMQ connection failed: {str(e)}"}

async def check_celery() -> Dict[str, Any]:
    """Check Celery worker status."""
    try:
        from app.celery_app import celery_app
        # Try to inspect active workers
        inspector = celery_app.control.inspect()
        stats = inspector.stats()
        if stats:
            return {"status": "healthy", "message": f"Celery workers active: {len(stats)}"}
        else:
            return {"status": "warning", "message": "No active Celery workers found"}
    except Exception as e:
        logger.error(f"Celery health check failed: {e}")
        return {"status": "unhealthy", "message": f"Celery check failed: {str(e)}"}

async def check_api_main() -> Dict[str, Any]:
    """Check main API connectivity."""
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.get(f"{settings.API_MAIN_BASE_URL}/health")
            if response.status_code == 200:
                return {"status": "healthy", "message": "Main API connection successful"}
            else:
                return {"status": "warning", "message": f"Main API returned status {response.status_code}"}
    except Exception as e:
        logger.error(f"Main API health check failed: {e}")
        return {"status": "unhealthy", "message": f"Main API connection failed: {str(e)}"}

async def check_llm_services() -> Dict[str, Any]:
    """Check LLM service connectivity."""
    services = {}
    
    # Check OpenAI
    if settings.OPENAI_API_KEY:
        try:
            import openai
            client = openai.OpenAI(api_key=settings.OPENAI_API_KEY)
            # Simple test call
            response = client.chat.completions.create(
                model="gpt-3.5-turbo",
                messages=[{"role": "user", "content": "Hello"}],
                max_tokens=5
            )
            services["openai"] = {"status": "healthy", "message": "OpenAI connection successful"}
        except Exception as e:
            services["openai"] = {"status": "unhealthy", "message": f"OpenAI connection failed: {str(e)}"}
    else:
        services["openai"] = {"status": "disabled", "message": "OpenAI API key not configured"}
    
    # Check Gemini
    if settings.GEMINI_API_KEY:
        try:
            import google.generativeai as genai
            genai.configure(api_key=settings.GEMINI_API_KEY)
            model = genai.GenerativeModel('gemini-pro')
            response = model.generate_content("Hello")
            services["gemini"] = {"status": "healthy", "message": "Gemini connection successful"}
        except Exception as e:
            services["gemini"] = {"status": "unhealthy", "message": f"Gemini connection failed: {str(e)}"}
    else:
        services["gemini"] = {"status": "disabled", "message": "Gemini API key not configured"}
    
    return services

@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Advanced health check",
    description="Comprehensive health check for all services and dependencies."
)
async def health_check(db: Session = Depends(get_db)):
    """
    Comprehensive health check endpoint.
    """
    logger.info("Health check requested")
    
    # Run all health checks concurrently
    health_tasks = [
        check_database(db),
        check_redis(),
        check_rabbitmq(),
        check_celery(),
        check_api_main(),
        check_llm_services()
    ]
    
    results = await asyncio.gather(*health_tasks, return_exceptions=True)
    
    # Process results
    services = {}
    overall_status = "healthy"
    
    # Database
    if isinstance(results[0], dict):
        services["database"] = results[0]
        if results[0]["status"] == "unhealthy":
            overall_status = "unhealthy"
    else:
        services["database"] = {"status": "unhealthy", "message": f"Database check failed: {str(results[0])}"}
        overall_status = "unhealthy"
    
    # Redis
    if isinstance(results[1], dict):
        services["redis"] = results[1]
        if results[1]["status"] == "unhealthy":
            overall_status = "unhealthy"
    else:
        services["redis"] = {"status": "unhealthy", "message": f"Redis check failed: {str(results[1])}"}
        overall_status = "unhealthy"
    
    # RabbitMQ
    if isinstance(results[2], dict):
        services["rabbitmq"] = results[2]
        if results[2]["status"] == "unhealthy":
            overall_status = "unhealthy"
    else:
        services["rabbitmq"] = {"status": "unhealthy", "message": f"RabbitMQ check failed: {str(results[2])}"}
        overall_status = "unhealthy"
    
    # Celery
    if isinstance(results[3], dict):
        services["celery"] = results[3]
        if results[3]["status"] == "unhealthy":
            overall_status = "unhealthy"
    else:
        services["celery"] = {"status": "unhealthy", "message": f"Celery check failed: {str(results[3])}"}
        overall_status = "unhealthy"
    
    # API Main
    if isinstance(results[4], dict):
        services["api_main"] = results[4]
        if results[4]["status"] == "unhealthy":
            overall_status = "unhealthy"
    else:
        services["api_main"] = {"status": "unhealthy", "message": f"API Main check failed: {str(results[4])}"}
        overall_status = "unhealthy"
    
    # LLM Services
    if isinstance(results[5], dict):
        services.update(results[5])
        # Check if any LLM service is unhealthy
        for service_name, service_status in results[5].items():
            if service_status["status"] == "unhealthy":
                overall_status = "warning"  # LLM failure is not critical
    
    return HealthResponse(
        status=overall_status,
        services=services,
        timestamp=datetime.now(timezone.utc).isoformat()
    )

@router.get(
    "/health/cache",
    response_model=CacheStatsResponse,
    summary="Cache statistics",
    description="Get cache statistics and health information."
)
async def cache_health():
    """
    Get cache statistics and health information.
    """
    try:
        stats = cache_stats()
        return CacheStatsResponse(**stats)
    except Exception as e:
        logger.error(f"Cache health check failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get cache statistics: {str(e)}"
        )

@router.get(
    "/health/circuit-breakers",
    response_model=Dict[str, CircuitBreakerStatsResponse],
    summary="Circuit breaker statistics",
    description="Get statistics for all circuit breakers."
)
async def circuit_breaker_health():
    """
    Get circuit breaker statistics.
    """
    try:
        # Import circuit breakers from orchestration logic
        from app.workers.orchestration_logic import api_main_circuit_breaker
        
        stats = {
            "api_main": CircuitBreakerStatsResponse(**api_main_circuit_breaker.get_stats())
        }
        
        return stats
    except Exception as e:
        logger.error(f"Circuit breaker health check failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get circuit breaker statistics: {str(e)}"
        )

@router.post(
    "/health/circuit-breakers/reset",
    summary="Reset circuit breakers",
    description="Reset all circuit breakers to closed state."
)
async def reset_circuit_breakers():
    """
    Reset all circuit breakers.
    """
    try:
        from app.workers.orchestration_logic import api_main_circuit_breaker
        
        api_main_circuit_breaker.reset()
        
        return {"message": "Circuit breakers reset successfully"}
    except Exception as e:
        logger.error(f"Circuit breaker reset failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to reset circuit breakers: {str(e)}"
        )

@router.get(
    "/health/simple",
    summary="Simple health check",
    description="Quick health check for load balancers."
)
async def simple_health_check():
    """
    Simple health check for load balancers.
    """
    return {"status": "ok", "timestamp": datetime.now(timezone.utc).isoformat()} 