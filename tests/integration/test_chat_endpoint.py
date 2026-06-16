"""
Integration tests for the chat endpoint.
Phase 2: Updated for reranking, citations, confidence, and Llama Guard.
"""

import pytest
from fastapi.testclient import TestClient
from unittest.mock import MagicMock

from app.main import app
from app.models.schemas import RankedChunk, LLMResult, Citation, GuardResult
from app.services.retrieval_service import RetrievalResult


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


def _setup_all_mocks() -> dict:
    """Create fully mocked Phase 2 services."""
    from app.dependencies import (
        get_retrieval_service,
        get_llm_service,
        get_guard_service,
        get_cached_settings,
    )

    mock_retrieval = MagicMock()
    mock_retrieval.retrieve_with_reranking.return_value = RetrievalResult(
        chunks=[
            RankedChunk(
                text="Python is a programming language.",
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
        answer="Python is a programming language created by Guido van Rossum.",
        citations=[Citation(source="test.txt", page=None, chunk_index=0, relevance_score=0.8)],
        confidence=0.75,
        chunks_used=1,
    )

    mock_guard = MagicMock()
    mock_guard.classify_input.return_value = GuardResult(is_safe=True)
    mock_guard.classify_output.return_value = GuardResult(is_safe=True)

    mock_settings = MagicMock()
    mock_settings.confidence_threshold = 0.3

    overrides = {
        get_retrieval_service: lambda: mock_retrieval,
        get_llm_service: lambda: mock_llm,
        get_guard_service: lambda: mock_guard,
        get_cached_settings: lambda: mock_settings,
    }

    return overrides


class TestChatEndpoint:
    """Integration tests for POST /api/chat."""

    def test_chat_success(self, client: TestClient) -> None:
        """Successful chat returns 200 with answer, citations, confidence."""
        overrides = _setup_all_mocks()
        app.dependency_overrides.update(overrides)

        try:
            response = client.post(
                "/api/chat",
                json={"question": "What is Python?"},
            )
            assert response.status_code == 200
            data = response.json()
            assert "answer" in data
            assert data["chunks_used"] == 1
            assert data["model"] == "qwen2.5:7b-instruct-q4_K_M"
            assert "citations" in data
            assert "confidence" in data
            assert "safety" in data
            assert data["safety"]["input_safe"] is True
            assert data["safety"]["output_safe"] is True
        finally:
            app.dependency_overrides.clear()

    def test_chat_empty_question_returns_422(self, client: TestClient) -> None:
        """Empty question should return 422."""
        response = client.post("/api/chat", json={"question": ""})
        assert response.status_code == 422

    def test_chat_missing_question_returns_422(self, client: TestClient) -> None:
        """Missing question field should return 422."""
        response = client.post("/api/chat", json={})
        assert response.status_code == 422

    def test_chat_llm_error_returns_503(self, client: TestClient) -> None:
        """LLM service error should return 503."""
        from app.dependencies import (
            get_retrieval_service,
            get_llm_service,
            get_guard_service,
            get_cached_settings,
        )
        from app.services.llm_service import LLMServiceError

        mock_retrieval = MagicMock()
        mock_retrieval.retrieve_with_reranking.return_value = RetrievalResult(
            chunks=[RankedChunk(text="Test", metadata={}, rerank_score=0.5)],
            citations=[],
            confidence=0.6,
        )

        mock_llm = MagicMock()
        mock_llm.generate_with_citations.side_effect = LLMServiceError("Ollama not running")

        mock_guard = MagicMock()
        mock_guard.classify_input.return_value = GuardResult(is_safe=True)

        mock_settings = MagicMock()
        mock_settings.confidence_threshold = 0.3

        app.dependency_overrides[get_retrieval_service] = lambda: mock_retrieval
        app.dependency_overrides[get_llm_service] = lambda: mock_llm
        app.dependency_overrides[get_guard_service] = lambda: mock_guard
        app.dependency_overrides[get_cached_settings] = lambda: mock_settings

        try:
            response = client.post("/api/chat", json={"question": "Hello?"})
            assert response.status_code == 503
        finally:
            app.dependency_overrides.clear()
