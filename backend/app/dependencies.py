"""
Dependency Injection.

Provides singleton service instances for FastAPI dependency injection.
Phase 2: Added reranker and guard services.
"""

from functools import lru_cache

from app.config import Settings, get_settings
from app.services.parser_service import ParserService
from app.services.chunking_service import ChunkingService
from app.services.embedding_service import EmbeddingService
from app.services.vector_service import VectorService
from app.services.retrieval_service import RetrievalService
from app.services.llm_service import LLMService
from app.services.guard_service import GuardService
from app.services.document_service import DocumentService
from app.security.sanitizer import DocumentSanitizer
from app.security.prompt_detector import PromptInjectionDetector
from app.security.prompt_isolator import PromptIsolator
from app.security.pii_service import PIIService
from app.security.secret_detector import SecretDetector


@lru_cache()
def get_cached_settings() -> Settings:
    """Return cached Settings singleton."""
    return get_settings()


@lru_cache()
def get_parser_service() -> ParserService:
    """Return cached ParserService singleton."""
    return ParserService()


@lru_cache()
def get_chunking_service() -> ChunkingService:
    """Return cached ChunkingService singleton."""
    settings = get_cached_settings()
    return ChunkingService(
        chunk_size=settings.chunk_size,
        chunk_overlap=settings.chunk_overlap,
    )


@lru_cache()
def get_embedding_service() -> EmbeddingService:
    """Return cached EmbeddingService singleton."""
    settings = get_cached_settings()
    return EmbeddingService(model_name=settings.embedding_model_name)


@lru_cache()
def get_vector_service() -> VectorService:
    """Return cached VectorService singleton."""
    settings = get_cached_settings()
    return VectorService(
        persist_dir=str(settings.chroma_persist_dir),
        collection_name=settings.chroma_collection_name,
    )


@lru_cache()
def get_guard_service() -> GuardService:
    """Return cached GuardService singleton."""
    settings = get_cached_settings()
    return GuardService(
        base_url=settings.ollama_base_url,
        model=settings.llama_guard_model,
        enabled=settings.llama_guard_enabled,
    )


@lru_cache()
def get_retrieval_service() -> RetrievalService:
    """Return cached RetrievalService singleton."""
    settings = get_cached_settings()
    return RetrievalService(
        embedding_service=get_embedding_service(),
        vector_service=get_vector_service(),
        top_k=settings.retrieval_top_k,
        initial_k=settings.retrieval_initial_k,
        similarity_threshold=settings.similarity_threshold,
    )


@lru_cache()
def get_llm_service() -> LLMService:
    """Return cached LLMService singleton."""
    settings = get_cached_settings()
    return LLMService(
        base_url=settings.ollama_base_url,
        model=settings.llm_model,
        temperature=settings.llm_temperature,
        max_tokens=settings.llm_max_tokens,
    )


@lru_cache()
def get_document_service() -> DocumentService:
    """Return cached DocumentService singleton."""
    return DocumentService(
        settings=get_cached_settings(),
        parser=get_parser_service(),
        chunker=get_chunking_service(),
        embedder=get_embedding_service(),
        vector_store=get_vector_service(),
        sanitizer=get_sanitizer_service(),
        pii_service=get_pii_service(),
        secret_detector=get_secret_detector_service(),
        prompt_detector=get_prompt_detector_service(),
    )


@lru_cache()
def get_sanitizer_service() -> DocumentSanitizer:
    """Return cached DocumentSanitizer singleton."""
    settings = get_cached_settings()
    return DocumentSanitizer(enabled=settings.document_sanitization_enabled)


@lru_cache()
def get_prompt_detector_service() -> PromptInjectionDetector:
    """Return cached PromptInjectionDetector singleton."""
    settings = get_cached_settings()
    return PromptInjectionDetector(threshold=settings.prompt_injection_threshold)


@lru_cache()
def get_prompt_isolator_service() -> PromptIsolator:
    """Return cached PromptIsolator singleton."""
    return PromptIsolator()


@lru_cache()
def get_pii_service() -> PIIService:
    """Return cached PIIService singleton."""
    settings = get_cached_settings()
    return PIIService(enabled=settings.pii_detection_enabled)


@lru_cache()
def get_secret_detector_service() -> SecretDetector:
    """Return cached SecretDetector singleton."""
    settings = get_cached_settings()
    return SecretDetector(enabled=settings.secret_detection_enabled)


from app.security.evidence_validator import EvidenceValidator
from nemoguardrails import RailsConfig, LLMRails
from pathlib import Path


@lru_cache()
def get_nemo_guardrails_service() -> LLMRails:
    """Return cached LLMRails (NeMo Guardrails) singleton."""
    config_dir = Path(__file__).parent / "security" / "guardrails_config"
    config = RailsConfig.from_path(str(config_dir))
    return LLMRails(config)


@lru_cache()
def get_evidence_validator_service() -> EvidenceValidator:
    """Return cached EvidenceValidator singleton."""
    settings = get_cached_settings()
    return EvidenceValidator(min_confidence=settings.confidence_threshold)

