"""
Integration tests for retrieval quality and distance-based threshold filtering.
"""

import pytest
from unittest.mock import MagicMock

from app.services.retrieval_service import RetrievalService, RetrievalResult
from app.models.schemas import RankedChunk


class TestRetrievalQuality:
    """Integration tests for the single-stage retrieval pipeline."""

    def _create_service(
        self,
        mock_query_results: dict | None = None,
        similarity_threshold: float = 0.7,
    ) -> RetrievalService:
        """Create a RetrievalService with mocked dependencies."""
        mock_embedding = MagicMock()
        mock_embedding.embed_query.return_value = [0.1] * 384

        mock_vector = MagicMock()
        mock_vector.query.return_value = mock_query_results or {
            "ids": [[]], "documents": [[]], "metadatas": [[]], "distances": [[]],
        }
        mock_vector.collection = MagicMock()
        mock_vector.collection.count.return_value = 10

        return RetrievalService(
            embedding_service=mock_embedding,
            vector_service=mock_vector,
            top_k=5,
            initial_k=20,
            similarity_threshold=similarity_threshold,
        )

    def test_threshold_filters_distant_chunks(self) -> None:
        """Chunks with distance > threshold should be filtered out."""
        results = {
            "ids": [["id1", "id2", "id3"]],
            "documents": [["close", "far", "medium"]],
            "metadatas": [[
                {"source": "a.txt", "page_numbers": "[]", "chunk_index": 0},
                {"source": "b.txt", "page_numbers": "[]", "chunk_index": 1},
                {"source": "c.txt", "page_numbers": "[]", "chunk_index": 2},
            ]],
            "distances": [[0.2, 0.9, 0.5]],  # threshold=0.7
        }

        service = self._create_service(
            mock_query_results=results,
            similarity_threshold=0.7,
        )
        result = service.retrieve_with_reranking("test query")

        # Only "close" (0.2) and "medium" (0.5) should pass
        assert len(result.chunks) == 2

    def test_empty_collection_returns_zero_confidence(self) -> None:
        """Empty results should give 0.0 confidence."""
        service = self._create_service()
        result = service.retrieve_with_reranking("test")

        assert result.confidence == 0.0
        assert result.chunks == []
        assert result.citations == []

    def test_distance_based_sorting_order(self) -> None:
        """Should sort results by distance ascending (closest first)."""
        results = {
            "ids": [["id1", "id2", "id3"]],
            "documents": [["least relevant", "most relevant", "mid relevant"]],
            "metadatas": [[
                {"source": "a.txt", "page_numbers": "[1]", "chunk_index": 0},
                {"source": "b.txt", "page_numbers": "[2]", "chunk_index": 1},
                {"source": "c.txt", "page_numbers": "[3]", "chunk_index": 2},
            ]],
            "distances": [[0.6, 0.1, 0.35]],
        }

        service = self._create_service(
            mock_query_results=results,
            similarity_threshold=0.7,
        )
        result = service.retrieve_with_reranking("query")

        assert len(result.chunks) == 3
        # Should be sorted: b.txt (0.1) -> c.txt (0.35) -> a.txt (0.6)
        assert result.chunks[0].text == "most relevant"
        assert result.chunks[0].distance == 0.1
        assert result.chunks[1].text == "mid relevant"
        assert result.chunks[1].distance == 0.35
        assert result.chunks[2].text == "least relevant"
        assert result.chunks[2].distance == 0.6

    def test_citations_generated_with_pages(self) -> None:
        """Citations should include page numbers and relevance scores."""
        results = {
            "ids": [["id1"]],
            "documents": [["content"]],
            "metadatas": [[{
                "source": "report.pdf",
                "page_numbers": "[5]",
                "chunk_index": 0,
            }]],
            "distances": [[0.25]],
        }

        service = self._create_service(
            mock_query_results=results,
        )
        result = service.retrieve_with_reranking("query")

        assert len(result.citations) == 1
        assert result.citations[0].source == "report.pdf"
        assert result.citations[0].page == 5
        # relevance_score = 1.0 - distance = 0.75
        assert result.citations[0].relevance_score == 0.75

    def test_confidence_reflects_distance_similarity(self) -> None:
        """Confidence should be based on similarity scores average."""
        results = {
            "ids": [["id1", "id2"]],
            "documents": [["a", "b"]],
            "metadatas": [[
                {"source": "a.txt", "page_numbers": "[]", "chunk_index": 0},
                {"source": "b.txt", "page_numbers": "[]", "chunk_index": 1},
            ]],
            "distances": [[0.1, 0.2]],
        }

        service = self._create_service(
            mock_query_results=results,
        )
        result = service.retrieve_with_reranking("query")
        # similarity_a = 0.9, similarity_b = 0.8 => avg = 0.85
        assert result.confidence == pytest.approx(0.85, abs=0.01)
