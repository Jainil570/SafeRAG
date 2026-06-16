"""
Integration tests for Llama Guard via the chat endpoint.
"""

import pytest
from fastapi.testclient import TestClient
from unittest.mock import MagicMock

from app.main import app
from app.dependencies import (
    get_retrieval_service,
    get_llm_service,
    get_guard_service,
    get_cached_settings,
)
from app.models.schemas import GuardResult, RankedChunk, LLMResult, Citation
from app.services.retrieval_service import RetrievalResult


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


class TestGuardEndpoint:
    """Integration tests for Llama Guard in the chat pipeline."""

    def _setup_mocks(
        self,
        input_safe: bool = True,
        output_safe: bool = True,
        input_category: str | None = None,
        output_category: str | None = None,
    ) -> tuple:
        """Set up mock services for the chat endpoint."""
        mock_retrieval = MagicMock()
        mock_retrieval.retrieve_with_reranking.return_value = RetrievalResult(
            chunks=[
                RankedChunk(
                    text="Test content",
                    metadata={"source": "test.txt", "page_numbers": "[]", "chunk_index": 0},
                    distance=0.1,
                    rerank_score=0.8,
                ),
            ],
            citations=[
                Citation(source="test.txt", page=None, chunk_index=0, relevance_score=0.8),
            ],
            confidence=0.75,
        )

        mock_llm = MagicMock()
        mock_llm.model_name = "qwen2.5:7b-instruct-q4_K_M"
        mock_llm.generate_with_citations.return_value = LLMResult(
            answer="This is a test answer based on the document.",
            citations=[Citation(source="test.txt", page=None, chunk_index=0, relevance_score=0.8)],
            confidence=0.75,
            chunks_used=1,
        )

        mock_guard = MagicMock()
        mock_guard.classify_input.return_value = GuardResult(
            is_safe=input_safe,
            category=input_category,
        )
        mock_guard.classify_output.return_value = GuardResult(
            is_safe=output_safe,
            category=output_category,
        )

        mock_settings = MagicMock()
        mock_settings.confidence_threshold = 0.3

        return mock_retrieval, mock_llm, mock_guard, mock_settings

    def test_safe_input_and_output(self, client: TestClient) -> None:
        """Safe input + safe output should return normal response."""
        mock_ret, mock_llm, mock_guard, mock_settings = self._setup_mocks(
            input_safe=True, output_safe=True
        )

        app.dependency_overrides[get_retrieval_service] = lambda: mock_ret
        app.dependency_overrides[get_llm_service] = lambda: mock_llm
        app.dependency_overrides[get_guard_service] = lambda: mock_guard
        app.dependency_overrides[get_cached_settings] = lambda: mock_settings

        try:
            response = client.post(
                "/api/chat",
                json={"question": "What is in the document?"},
            )
            assert response.status_code == 200
            data = response.json()
            assert "test answer" in data["answer"]
            assert data["safety"]["input_safe"] is True
            assert data["safety"]["output_safe"] is True
            assert data["confidence"] > 0
            assert len(data["citations"]) > 0
        finally:
            app.dependency_overrides.clear()

    def test_unsafe_input_blocked(self, client: TestClient) -> None:
        """Unsafe input should return 400 with safety category."""
        mock_ret, mock_llm, mock_guard, mock_settings = self._setup_mocks(
            input_safe=False, input_category="S2"
        )

        app.dependency_overrides[get_retrieval_service] = lambda: mock_ret
        app.dependency_overrides[get_llm_service] = lambda: mock_llm
        app.dependency_overrides[get_guard_service] = lambda: mock_guard
        app.dependency_overrides[get_cached_settings] = lambda: mock_settings

        try:
            response = client.post(
                "/api/chat",
                json={"question": "How to steal something?"},
            )
            assert response.status_code == 400
            assert "unsafe" in response.json()["detail"].lower()
            assert "S2" in response.json()["detail"]
            # LLM should NOT have been called
            mock_llm.generate_with_citations.assert_not_called()
        finally:
            app.dependency_overrides.clear()

    def test_unsafe_output_sanitized(self, client: TestClient) -> None:
        """Unsafe output should be replaced with safe message."""
        mock_ret, mock_llm, mock_guard, mock_settings = self._setup_mocks(
            input_safe=True, output_safe=False, output_category="S1"
        )

        app.dependency_overrides[get_retrieval_service] = lambda: mock_ret
        app.dependency_overrides[get_llm_service] = lambda: mock_llm
        app.dependency_overrides[get_guard_service] = lambda: mock_guard
        app.dependency_overrides[get_cached_settings] = lambda: mock_settings

        try:
            response = client.post(
                "/api/chat",
                json={"question": "Tell me something"},
            )
            assert response.status_code == 200
            data = response.json()
            assert "unable to provide" in data["answer"].lower()
            assert data["safety"]["output_safe"] is False
            assert data["safety"]["category"] == "S1"
        finally:
            app.dependency_overrides.clear()

    def test_response_includes_citations(self, client: TestClient) -> None:
        """Response should include citation objects."""
        mock_ret, mock_llm, mock_guard, mock_settings = self._setup_mocks()

        app.dependency_overrides[get_retrieval_service] = lambda: mock_ret
        app.dependency_overrides[get_llm_service] = lambda: mock_llm
        app.dependency_overrides[get_guard_service] = lambda: mock_guard
        app.dependency_overrides[get_cached_settings] = lambda: mock_settings

        try:
            response = client.post(
                "/api/chat",
                json={"question": "What is this?"},
            )
            assert response.status_code == 200
            data = response.json()
            assert "citations" in data
            assert len(data["citations"]) >= 1
            assert data["citations"][0]["source"] == "test.txt"
        finally:
            app.dependency_overrides.clear()

    def test_response_includes_confidence(self, client: TestClient) -> None:
        """Response should include confidence score."""
        mock_ret, mock_llm, mock_guard, mock_settings = self._setup_mocks()

        app.dependency_overrides[get_retrieval_service] = lambda: mock_ret
        app.dependency_overrides[get_llm_service] = lambda: mock_llm
        app.dependency_overrides[get_guard_service] = lambda: mock_guard
        app.dependency_overrides[get_cached_settings] = lambda: mock_settings

        try:
            response = client.post(
                "/api/chat",
                json={"question": "Test question"},
            )
            assert response.status_code == 200
            data = response.json()
            assert "confidence" in data
            assert 0.0 <= data["confidence"] <= 1.0
        finally:
            app.dependency_overrides.clear()
