"""
Document Service.

Orchestrates the full document upload pipeline:
validate → hash → duplicate check → save → parse → chunk → embed → store.
Phase 2: Uses parse_with_metadata() and chunk_with_metadata() for rich metadata.
"""

import uuid
from pathlib import Path

from loguru import logger

from app.config import Settings
from app.utils.file_validation import validate_file, FileValidationError
from app.utils.hashing import compute_sha256
from app.utils.sanitization import sanitize_filename
from app.services.parser_service import ParserService
from app.services.chunking_service import ChunkingService
from app.services.embedding_service import EmbeddingService
from app.services.vector_service import VectorService


class DocumentServiceError(Exception):
    """Raised when document processing fails."""

    def __init__(self, message: str) -> None:
        self.message = message
        super().__init__(self.message)


class DuplicateDocumentError(Exception):
    """Raised when a duplicate document is detected."""

    def __init__(self, sha256: str) -> None:
        self.sha256 = sha256
        self.message = "This document has already been uploaded."
        super().__init__(self.message)


class DocumentService:
    """Orchestrates the document upload and processing pipeline."""

    def __init__(
        self,
        settings: Settings,
        parser: ParserService,
        chunker: ChunkingService,
        embedder: EmbeddingService,
        vector_store: VectorService,
        sanitizer=None,
        pii_service=None,
        secret_detector=None,
        prompt_detector=None,
    ) -> None:
        self._settings = settings
        self._parser = parser
        self._chunker = chunker
        self._embedder = embedder
        self._vector_store = vector_store
        
        # Lazy initialization of security services if not injected
        if settings.document_sanitization_enabled:
            from app.security.sanitizer import DocumentSanitizer
            self._sanitizer = sanitizer or DocumentSanitizer(enabled=True)
        else:
            self._sanitizer = None
            
        if settings.pii_detection_enabled:
            from app.security.pii_service import PIIService
            self._pii_service = pii_service or PIIService(enabled=True)
        else:
            self._pii_service = None

        if settings.secret_detection_enabled:
            from app.security.secret_detector import SecretDetector
            self._secret_detector = secret_detector or SecretDetector(enabled=True)
        else:
            self._secret_detector = None

        # Always enable prompt detector for indirect prompt injection check during upload
        from app.security.prompt_detector import PromptInjectionDetector
        self._prompt_detector = prompt_detector or PromptInjectionDetector(
            threshold=settings.prompt_injection_threshold
        )

    def process_upload(
        self, filename: str, file_content: bytes, background_tasks = None
    ) -> dict:
        """
        Process a document upload through the full pipeline.
        Supports optional background tasks for async indexing.
        """
        import json
        import time

        # 1. Validate file
        logger.info("Processing upload: {}", filename)
        validate_file(filename, file_content, self._settings)

        # 2. Sanitize filename
        safe_filename = sanitize_filename(filename)
        logger.info("Sanitized filename: {} → {}", filename, safe_filename)

        # 3. Compute SHA256
        sha256 = compute_sha256(file_content)
        logger.info("SHA256: {}", sha256[:16] + "...")

        # 4. Check for duplicates
        if self._vector_store.check_duplicate(sha256):
            raise DuplicateDocumentError(sha256)

        # 5. Save file to disk
        document_id = str(uuid.uuid4())
        file_path = self._save_file(document_id, safe_filename, file_content)

        # Initialize status file
        status_file = self._settings.upload_dir / document_id / "status.json"
        status_data = {
            "document_id": document_id,
            "filename": safe_filename,
            "sha256": sha256,
            "status": "processing",
            "chunk_count": 0,
            "created_at": time.time(),
            "error": None
        }
        with open(status_file, "w", encoding="utf-8") as f:
            json.dump(status_data, f, indent=2)

        if background_tasks is not None:
            logger.info("Scheduling background indexing for document_id: {}", document_id)
            background_tasks.add_task(
                self.index_document_task,
                document_id,
                safe_filename,
                file_path,
                sha256
            )
            return {
                "document_id": document_id,
                "filename": safe_filename,
                "sha256": sha256,
                "chunk_count": 0,
                "status": "processing"
            }

        # Synchronous execution
        try:
            chunk_count = self._run_indexing(document_id, safe_filename, file_path, sha256)
            status_data["status"] = "completed"
            status_data["chunk_count"] = chunk_count
            with open(status_file, "w", encoding="utf-8") as f:
                json.dump(status_data, f, indent=2)
            
            return {
                "document_id": document_id,
                "filename": safe_filename,
                "sha256": sha256,
                "chunk_count": chunk_count,
                "status": "completed"
            }
        except Exception as e:
            status_data["status"] = "failed"
            status_data["error"] = str(e)
            with open(status_file, "w", encoding="utf-8") as f:
                json.dump(status_data, f, indent=2)
            raise

    def index_document_task(
        self, document_id: str, filename: str, file_path: Path, sha256: str
    ) -> None:
        """Background task for document parsing, chunking, and embedding."""
        import json
        logger.info("Starting background indexing task for document_id: {}", document_id)
        status_file = self._settings.upload_dir / document_id / "status.json"
        try:
            chunk_count = self._run_indexing(document_id, filename, file_path, sha256)
            if status_file.exists():
                with open(status_file, "r", encoding="utf-8") as f:
                    status_data = json.load(f)
                status_data["status"] = "completed"
                status_data["chunk_count"] = chunk_count
                with open(status_file, "w", encoding="utf-8") as f:
                    json.dump(status_data, f, indent=2)
            logger.info("Background indexing task completed successfully for document_id: {}", document_id)
        except Exception as e:
            logger.error("Background indexing task failed for document_id: {}. Error: {}", document_id, str(e))
            if status_file.exists():
                try:
                    with open(status_file, "r", encoding="utf-8") as f:
                        status_data = json.load(f)
                    status_data["status"] = "failed"
                    status_data["error"] = str(e)
                    with open(status_file, "w", encoding="utf-8") as f:
                        json.dump(status_data, f, indent=2)
                except Exception as ex:
                    logger.error("Failed to write failure status: {}", str(ex))

    def _run_indexing(
        self, document_id: str, filename: str, file_path: Path, sha256: str
    ) -> int:
        """Performs parser, chunker, embedder, and vector DB insertion operations."""
        # 6. Parse document with metadata (Phase 2)
        pages = self._parser.parse_with_metadata(file_path)
        logger.info("Parsed {} pages from {}", len(pages), filename)

        # Apply security transformations and checks to parsed pages (Phase 3)
        sanitized_pages = []
        for page in pages:
            text = page.text
            
            # Check for prompt injection (indirect prompt injection) in the parsed text
            if self._prompt_detector:
                result = self._prompt_detector.detect(text)
                if result.is_injection:
                    # Log security event and block upload
                    logger.bind(security=True).warning(
                        "Blocked malicious upload: indirect prompt injection detected in {} on page {}",
                        filename, page.page_number
                    )
                    raise DocumentServiceError(
                        f"Security Alert: Malicious content detected in document (Page {page.page_number}): "
                        f"Prompt injection pattern matched."
                    )

            # Sanitize XML/HTML/Markdown
            if self._sanitizer:
                text = self._sanitizer.sanitize(text)

            # Redact secrets
            if self._secret_detector:
                text = self._secret_detector.redact(text)

            # Mask PII
            if self._pii_service:
                text = self._pii_service.mask(text)

            # Create updated PageContent with sanitized/masked text
            from app.models.schemas import PageContent
            sanitized_pages.append(
                PageContent(
                    page_number=page.page_number,
                    text=text
                )
            )

        # 7. Chunk with metadata (Phase 2)
        chunk_metas = self._chunker.chunk_with_metadata(
            pages=sanitized_pages,
            source=filename,
        )
        if not chunk_metas:
            raise DocumentServiceError("Document produced no text chunks.")

        chunk_texts = [cm.text for cm in chunk_metas]
        logger.info("Created {} chunks with metadata", len(chunk_texts))

        # 8. Generate embeddings
        embeddings = self._embedder.embed_texts(chunk_texts)
        logger.info("Generated {} embeddings", len(embeddings))

        # 9. Store in ChromaDB with rich metadata
        self._vector_store.add_documents(
            document_id=document_id,
            chunks=chunk_texts,
            embeddings=embeddings,
            filename=filename,
            sha256=sha256,
            chunk_metadatas=chunk_metas,
        )
        return len(chunk_texts)

    def list_documents(self) -> list[dict]:
        """Scan upload directory to list all documents with their statuses."""
        import json
        import time
        documents = []
        upload_dir = self._settings.upload_dir
        if not upload_dir.exists():
            return []

        for path in upload_dir.iterdir():
            if path.is_dir():
                document_id = path.name
                status_file = path / "status.json"
                
                # Check for status.json
                if status_file.exists():
                    try:
                        with open(status_file, "r", encoding="utf-8") as f:
                            doc_status = json.load(f)
                            documents.append(doc_status)
                    except Exception as e:
                        logger.error("Failed to read status file in {}: {}", path, str(e))
                else:
                    # Self-healing: reconstruct status if missing but doc was uploaded
                    files = [f for f in path.iterdir() if f.is_file() and f.name != "status.json"]
                    if files:
                        filename = files[0].name
                        # Check in ChromaDB
                        try:
                            results = self._vector_store.collection.get(
                                where={"document_id": document_id},
                                limit=1
                            )
                            has_chunks = len(results.get("ids", [])) > 0
                            chunk_count = 0
                            if has_chunks:
                                chunk_results = self._vector_store.collection.get(
                                    where={"document_id": document_id}
                                )
                                chunk_count = len(chunk_results.get("ids", []))
                            
                            status = "completed" if has_chunks else "failed"
                            
                            # Reconstruct status data
                            reconstructed = {
                                "document_id": document_id,
                                "filename": filename,
                                "sha256": "unknown",
                                "status": status,
                                "chunk_count": chunk_count,
                                "created_at": path.stat().st_mtime,
                                "error": None if status == "completed" else "Unknown error during initialization"
                            }
                            with open(status_file, "w", encoding="utf-8") as f:
                                json.dump(reconstructed, f, indent=2)
                            documents.append(reconstructed)
                        except Exception as e:
                            logger.error("Self-healing failed for document_id: {}. Error: {}", document_id, str(e))
        return documents

    def delete_document(self, document_id: str) -> None:
        """Deletes document chunks from ChromaDB and file from disk."""
        import shutil
        logger.info("Deleting document document_id: {}", document_id)
        # Delete from ChromaDB
        self._vector_store.delete_document(document_id)
        # Delete folder on disk
        dir_path = self._settings.upload_dir / document_id
        if dir_path.exists():
            shutil.rmtree(dir_path)
            logger.info("Deleted document folder on disk: {}", dir_path)

    def _save_file(
        self, document_id: str, filename: str, content: bytes
    ) -> Path:
        """Save uploaded file to the uploads directory."""
        upload_dir = self._settings.upload_dir / document_id
        upload_dir.mkdir(parents=True, exist_ok=True)

        file_path = upload_dir / filename
        file_path.write_bytes(content)
        logger.info("File saved to: {}", file_path)
        return file_path

