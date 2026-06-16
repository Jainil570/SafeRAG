"""
Integration tests for the document upload endpoint.
"""

import pytest
from fastapi.testclient import TestClient
from unittest.mock import MagicMock

from app.main import app
from app.dependencies import get_document_service


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


class TestUploadEndpoint:
    """Integration tests for POST /api/documents/upload."""

    def test_upload_txt_success(self, client: TestClient) -> None:
        """Successful TXT upload returns 200 with document info."""
        mock_service = MagicMock()
        mock_service.process_upload.return_value = {
            "document_id": "test-uuid-1234",
            "filename": "test.txt",
            "sha256": "abc123" * 10 + "abcd",
            "chunk_count": 3,
        }

        app.dependency_overrides[get_document_service] = lambda: mock_service

        try:
            response = client.post(
                "/api/documents/upload",
                files={"file": ("test.txt", b"Test content for upload.", "text/plain")},
            )
            assert response.status_code == 200
            data = response.json()
            assert data["document_id"] == "test-uuid-1234"
            assert data["filename"] == "test.txt"
            assert data["chunk_count"] == 3
            assert "message" in data
            mock_service.process_upload.assert_called_once()
        finally:
            app.dependency_overrides.clear()

    def test_upload_no_file_returns_422(self, client: TestClient) -> None:
        """Missing file should return 422."""
        response = client.post("/api/documents/upload")
        assert response.status_code == 422

    def test_upload_duplicate_returns_409(self, client: TestClient) -> None:
        """Duplicate document should return 409."""
        from app.services.document_service import DuplicateDocumentError

        mock_service = MagicMock()
        mock_service.process_upload.side_effect = DuplicateDocumentError("abc123")
        app.dependency_overrides[get_document_service] = lambda: mock_service

        try:
            response = client.post(
                "/api/documents/upload",
                files={"file": ("test.txt", b"Duplicate content.", "text/plain")},
            )
            assert response.status_code == 409
            assert "already been uploaded" in response.json()["detail"]
        finally:
            app.dependency_overrides.clear()

    def test_upload_invalid_file_returns_400(self, client: TestClient) -> None:
        """Invalid file validation should return 400."""
        from app.utils.file_validation import FileValidationError

        mock_service = MagicMock()
        mock_service.process_upload.side_effect = FileValidationError("Bad file type")
        app.dependency_overrides[get_document_service] = lambda: mock_service

        try:
            response = client.post(
                "/api/documents/upload",
                files={"file": ("test.exe", b"Evil content.", "application/octet-stream")},
            )
            assert response.status_code == 400
        finally:
            app.dependency_overrides.clear()

    def test_health_endpoint(self, client: TestClient) -> None:
        """Health check should return 200 with status."""
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert "version" in data
