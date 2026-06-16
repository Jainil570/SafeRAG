"""
Settings API Router.

Allows dynamic read and write of active safety config settings.
"""

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from app.dependencies import get_cached_settings, get_document_service, get_sanitizer_service, get_prompt_detector_service, get_pii_service, get_secret_detector_service, get_nemo_guardrails_service, get_evidence_validator_service, get_guard_service, get_vector_service, get_embedding_service, get_retrieval_service, get_llm_service
from app.config import Settings
from loguru import logger

router = APIRouter(prefix="/api/settings", tags=["settings"])

class SettingsUpdateSchema(BaseModel):
    llama_guard_enabled: bool | None = None
    pii_detection_enabled: bool | None = None
    secret_detection_enabled: bool | None = None
    document_sanitization_enabled: bool | None = None
    security_log_enabled: bool | None = None
    similarity_threshold: float | None = None
    confidence_threshold: float | None = None
    prompt_injection_threshold: float | None = None

def clear_dependency_caches():
    """Clear all lru_caches in app.dependencies so singletons rebuild with new settings."""
    get_cached_settings.cache_clear()
    get_sanitizer_service.cache_clear()
    get_prompt_detector_service.cache_clear()
    get_pii_service.cache_clear()
    get_secret_detector_service.cache_clear()
    get_nemo_guardrails_service.cache_clear()
    get_evidence_validator_service.cache_clear()
    get_document_service.cache_clear()
    get_guard_service.cache_clear()
    get_vector_service.cache_clear()
    get_embedding_service.cache_clear()
    get_retrieval_service.cache_clear()
    get_llm_service.cache_clear()
    logger.info("Cleared all dependency singleton caches.")

@router.get("", response_model=dict)
def get_current_settings(settings: Settings = Depends(get_cached_settings)):
    """Fetch the currently active system settings."""
    return {
        "llama_guard_enabled": settings.llama_guard_enabled,
        "pii_detection_enabled": settings.pii_detection_enabled,
        "secret_detection_enabled": settings.secret_detection_enabled,
        "document_sanitization_enabled": settings.document_sanitization_enabled,
        "security_log_enabled": settings.security_log_enabled,
        "similarity_threshold": settings.similarity_threshold,
        "confidence_threshold": settings.confidence_threshold,
        "prompt_injection_threshold": settings.prompt_injection_threshold,
        "app_version": settings.app_version,
        "llm_model": settings.llm_model,
        "embedding_model": settings.embedding_model_name
    }

@router.patch("", response_model=dict)
def update_settings(
    payload: SettingsUpdateSchema,
    settings: Settings = Depends(get_cached_settings)
):
    """Update active safety configuration parameters dynamically."""
    try:
        updated = {}
        for key, value in payload.model_dump(exclude_unset=True).items():
            if hasattr(settings, key):
                setattr(settings, key, value)
                updated[key] = value
                
        # Clear caches so singletons pick up changes
        clear_dependency_caches()
        
        logger.info("Dynamically updated settings: {}", updated)
        return {"status": "success", "updated": updated}
    except Exception as e:
        logger.error("Failed to update settings: {}", str(e))
        raise HTTPException(status_code=500, detail="Failed to update configuration.")
