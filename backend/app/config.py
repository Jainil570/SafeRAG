"""
SafeRAG Configuration Module.

Centralized configuration management using Pydantic BaseSettings.
All settings can be overridden via environment variables.
"""

from pathlib import Path
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application configuration with environment variable support."""

    # --- Application ---
    app_name: str = "SafeRAG"
    app_version: str = "0.3.0"
    debug: bool = False

    # --- Server ---
    host: str = "0.0.0.0"
    port: int = 8000
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]

    # --- File Upload ---
    upload_dir: Path = Path("uploads")
    max_file_size_mb: int = 50
    allowed_extensions: list[str] = [".pdf", ".docx", ".txt"]
    allowed_mime_types: list[str] = [
        "application/pdf",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "text/plain",
    ]

    # --- Chunking ---
    chunk_size: int = 512
    chunk_overlap: int = 50

    # --- Embedding ---
    embedding_model_name: str = "BAAI/bge-small-en-v1.5"
    embedding_dimension: int = 384

    # --- ChromaDB ---
    chroma_persist_dir: Path = Path("chroma_data")
    chroma_collection_name: str = "saferag_documents"

    # --- Ollama / LLM ---
    ollama_base_url: str = "http://localhost:11434"
    llm_model: str = "qwen2.5:7b-instruct-q4_K_M"
    llm_temperature: float = 0.1
    llm_max_tokens: int = 2048

    # --- Retrieval ---
    retrieval_top_k: int = 5
    retrieval_initial_k: int = 20
    similarity_threshold: float = 0.55
    confidence_threshold: float = 0.45

    # --- Llama Guard ---
    llama_guard_model: str = "llama-guard3:1b"
    llama_guard_enabled: bool = True

    # --- Security Hardening (Phase 3) ---
    prompt_injection_threshold: float = 0.5
    pii_detection_enabled: bool = True
    secret_detection_enabled: bool = True
    document_sanitization_enabled: bool = True
    security_log_enabled: bool = True

    # --- Logging ---
    log_dir: Path = Path("logs")
    log_level: str = "INFO"
    log_rotation: str = "10 MB"
    log_retention: str = "7 days"

    @property
    def max_file_size_bytes(self) -> int:
        """Return max file size in bytes."""
        return self.max_file_size_mb * 1024 * 1024

    model_config = {"env_prefix": "SAFERAG_", "env_file": ".env", "extra": "ignore"}


def get_settings() -> Settings:
    """Create and return a Settings instance."""
    return Settings()
