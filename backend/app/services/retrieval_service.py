"""
Retrieval Service.

Retrieval pipeline:
1. Broad initial retrieval from ChromaDB
2. Similarity threshold filtering
3. Distance sorting
4. Top-K selection

Phase 2: Dynamic retrieval with confidence scoring.
"""

import json
import math
from loguru import logger

from app.models.schemas import RankedChunk, Citation
from app.services.embedding_service import EmbeddingService
from app.services.vector_service import VectorService


class RetrievalResult:
    """Structured result from the retrieval pipeline."""

    def __init__(
        self,
        chunks: list[RankedChunk],
        citations: list[Citation],
        confidence: float,
    ) -> None:
        self.chunks = chunks
        self.citations = citations
        self.confidence = confidence


class RetrievalService:
    """Single-stage retrieval: embed → broad search → threshold → distance sort → top-K."""

    def __init__(
        self,
        embedding_service: EmbeddingService,
        vector_service: VectorService,
        top_k: int = 5,
        initial_k: int = 20,
        similarity_threshold: float = 0.7,
    ) -> None:
        """
        Initialize retrieval service.

        Args:
            embedding_service: Service for generating query embeddings.
            vector_service: Service for vector store operations.
            top_k: Final number of results after threshold filtering.
            initial_k: Number of candidates from initial retrieval.
            similarity_threshold: Max cosine distance to accept (lower = stricter).
        """
        self._embedding_service = embedding_service
        self._vector_service = vector_service
        self._top_k = top_k
        self._initial_k = initial_k
        self._similarity_threshold = similarity_threshold

    def retrieve(self, query: str) -> list[dict]:
        """
        Retrieve relevant chunks (Phase 1 backward-compatible interface).

        Returns list of dicts with text, metadata, distance.
        """
        result = self.retrieve_with_reranking(query)
        # Convert RankedChunks back to dicts for backward compat
        return [
            {
                "text": chunk.text,
                "metadata": chunk.metadata,
                "distance": chunk.distance,
                "rerank_score": chunk.rerank_score,
            }
            for chunk in result.chunks
        ]

    def retrieve_with_reranking(self, query: str) -> RetrievalResult:
        """
        Retrieves candidate chunks, filters by similarity threshold, sorts by distance,
        and generates citations and confidence score.

        Args:
            query: User's question.

        Returns:
            RetrievalResult with ranked chunks, citations, and confidence.
        """
        logger.info("Retrieving chunks for query: '{}'", query[:100])

        # Step 1: Embed query
        query_embedding = self._embedding_service.embed_query(query)

        # Step 2: Retrieval from ChromaDB
        raw_results = self._vector_service.query(
            query_embedding=query_embedding,
            top_k=self._initial_k,
        )

        # Step 3: Format and filter by threshold
        candidates: list[RankedChunk] = []
        if raw_results["ids"] and raw_results["ids"][0]:
            for i in range(len(raw_results["ids"][0])):
                distance = raw_results["distances"][0][i]
                if distance <= self._similarity_threshold:
                    similarity_score = round(max(1.0 - distance, 0.0), 4)
                    candidates.append(
                        RankedChunk(
                            text=raw_results["documents"][0][i],
                            metadata=raw_results["metadatas"][0][i],
                            distance=distance,
                            rerank_score=similarity_score,  # Retained for API compatibility
                        )
                    )

        # Sort candidates by distance ascending (closest first)
        candidates.sort(key=lambda x: x.distance)

        # Take top_k
        ranked = candidates[:self._top_k]

        logger.info(
            "Retrieval: {} candidates fetched, {} passed threshold (≤{:.2f}), {} returned",
            len(raw_results["ids"][0]) if raw_results["ids"] and raw_results["ids"][0] else 0,
            len(candidates),
            self._similarity_threshold,
            len(ranked),
        )

        if not ranked:
            return RetrievalResult(chunks=[], citations=[], confidence=0.0)

        # Step 4: Generate citations
        citations = self._build_citations(ranked)

        # Step 5: Calculate confidence
        confidence = self._calculate_confidence(ranked)

        logger.info(
            "Retrieved {} chunks, confidence: {:.3f}",
            len(ranked),
            confidence,
        )
        return RetrievalResult(
            chunks=ranked,
            citations=citations,
            confidence=confidence,
        )

    def _build_citations(self, chunks: list[RankedChunk]) -> list[Citation]:
        """Build citation objects from ranked chunks."""
        citations: list[Citation] = []

        for chunk in chunks:
            meta = chunk.metadata
            page_nums_raw = meta.get("page_numbers", "[]")

            # Parse page numbers from JSON string
            try:
                page_nums = json.loads(page_nums_raw) if isinstance(page_nums_raw, str) else page_nums_raw
            except (json.JSONDecodeError, TypeError):
                page_nums = []

            page = page_nums[0] if page_nums else None

            citations.append(
                Citation(
                    source=meta.get("source", meta.get("filename", "unknown")),
                    page=page,
                    chunk_index=meta.get("chunk_index", 0),
                    relevance_score=chunk.rerank_score,
                    text_preview=chunk.text[:150] + "..." if len(chunk.text) > 150 else chunk.text,
                )
            )

        return citations

    def _calculate_confidence(self, chunks: list[RankedChunk]) -> float:
        """
        Calculate confidence score from similarity scores.

        Uses the average of the similarity scores (1.0 - distance).

        Args:
            chunks: Ranked chunks with scores.

        Returns:
            Confidence score between 0.0 and 1.0.
        """
        if not chunks:
            return 0.0

        scores = [c.rerank_score for c in chunks]
        avg_score = sum(scores) / len(scores)

        return round(min(max(avg_score, 0.0), 1.0), 4)
