"""
Unit tests for confidence score calculation using similarity scores.
"""

import pytest
from unittest.mock import MagicMock

from app.models.schemas import RankedChunk


class TestConfidenceCalculation:
    """Tests for retrieval confidence scoring using similarity scores."""

    def _get_service(self):
        """Create a RetrievalService with mocked dependencies."""
        from app.services.retrieval_service import RetrievalService

        return RetrievalService(
            embedding_service=MagicMock(),
            vector_service=MagicMock(),
        )

    def test_empty_chunks_zero_confidence(self) -> None:
        """No chunks should produce 0.0 confidence."""
        service = self._get_service()
        assert service._calculate_confidence([]) == 0.0

    def test_high_similarity_high_confidence(self) -> None:
        """High similarity scores should produce high confidence."""
        service = self._get_service()
        chunks = [
            RankedChunk(text="a", rerank_score=0.9),
            RankedChunk(text="b", rerank_score=0.8),
            RankedChunk(text="c", rerank_score=0.7),
        ]
        # avg = 0.8
        assert service._calculate_confidence(chunks) == pytest.approx(0.8, abs=0.01)

    def test_low_similarity_low_confidence(self) -> None:
        """Low similarity scores should produce low confidence."""
        service = self._get_service()
        chunks = [
            RankedChunk(text="a", rerank_score=0.2),
            RankedChunk(text="b", rerank_score=0.1),
        ]
        # avg = 0.15
        assert service._calculate_confidence(chunks) == pytest.approx(0.15, abs=0.01)

    def test_confidence_bounded_0_to_1(self) -> None:
        """Confidence should always be bounded between 0 and 1."""
        service = self._get_service()
        chunks_high = [RankedChunk(text="a", rerank_score=1.5)]
        assert service._calculate_confidence(chunks_high) == 1.0

        chunks_low = [RankedChunk(text="a", rerank_score=-0.5)]
        assert service._calculate_confidence(chunks_low) == 0.0

    def test_single_chunk_confidence(self) -> None:
        """Single chunk should produce its exact similarity score as confidence."""
        service = self._get_service()
        chunks = [RankedChunk(text="only chunk", rerank_score=0.85)]
        assert service._calculate_confidence(chunks) == pytest.approx(0.85, abs=0.001)

    def test_mixed_scores_moderate_confidence(self) -> None:
        """Mix of positive/moderate scores → moderate confidence."""
        service = self._get_service()
        chunks = [
            RankedChunk(text="a", rerank_score=0.9),
            RankedChunk(text="b", rerank_score=0.4),
            RankedChunk(text="c", rerank_score=0.5),
        ]
        # avg = (0.9 + 0.4 + 0.5) / 3 = 0.6
        assert service._calculate_confidence(chunks) == pytest.approx(0.6, abs=0.01)
