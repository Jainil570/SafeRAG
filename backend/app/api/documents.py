"""
Documents API Router.

Handles document upload with full validation pipeline.
"""

from fastapi import APIRouter, UploadFile, File, HTTPException, Depends, BackgroundTasks

from app.dependencies import get_document_service, get_cached_settings
from app.config import Settings
from app.models.responses import UploadResponse, ErrorResponse
from app.services.document_service import (
    DocumentService,
    DocumentServiceError,
    DuplicateDocumentError,
)
from app.utils.file_validation import FileValidationError
from loguru import logger

router = APIRouter(prefix="/api/documents", tags=["documents"])


@router.post(
    "/upload",
    response_model=UploadResponse,
    responses={
        400: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
        500: {"model": ErrorResponse},
    },
)
async def upload_document(
    file: UploadFile = File(...),
    background_tasks: BackgroundTasks = BackgroundTasks(),
    document_service: DocumentService = Depends(get_document_service),
    settings: Settings = Depends(get_cached_settings),
) -> UploadResponse:
    """
    Upload and process a document (PDF, DOCX, or TXT).

    The document goes through: validation → hashing → duplicate check →
    saving → parsing → chunking → embedding → vector storage.
    """
    if not file.filename:
        raise HTTPException(status_code=400, detail="No filename provided.")

    logger.info("Upload request received: {}", file.filename)

    try:
        # Read file content
        content = await file.read()
        if not content:
            raise HTTPException(status_code=400, detail="Empty file uploaded.")

        # Process through the document pipeline
        result = document_service.process_upload(
            filename=file.filename,
            file_content=content,
            background_tasks=background_tasks
        )

        return UploadResponse(
            document_id=result["document_id"],
            filename=result["filename"],
            sha256=result["sha256"],
            chunk_count=result["chunk_count"],
        )

    except FileValidationError as e:
        logger.warning("File validation failed: {}", e.message)
        raise HTTPException(status_code=400, detail=e.message)

    except DuplicateDocumentError as e:
        logger.info("Duplicate upload rejected: {}", e.sha256[:16])
        raise HTTPException(status_code=409, detail=e.message)

    except DocumentServiceError as e:
        logger.error("Document processing error: {}", e.message)
        raise HTTPException(status_code=500, detail=e.message)

    except Exception as e:
        logger.error("Unexpected upload error: {}", str(e))
        raise HTTPException(status_code=500, detail="Internal server error.")


@router.get("", response_model=list[dict])
def list_documents(
    document_service: DocumentService = Depends(get_document_service),
):
    """List all documents with their statuses."""
    try:
        return document_service.list_documents()
    except Exception as e:
        logger.error("Failed to list documents: {}", str(e))
        raise HTTPException(status_code=500, detail="Failed to retrieve documents.")


@router.delete("/{document_id}")
def delete_document(
    document_id: str,
    document_service: DocumentService = Depends(get_document_service),
):
    """Delete a document from index and disk."""
    try:
        document_service.delete_document(document_id)
        return {"status": "success", "message": f"Document {document_id} deleted."}
    except Exception as e:
        logger.error("Failed to delete document {}: {}", document_id, str(e))
        raise HTTPException(status_code=500, detail="Failed to delete document.")
