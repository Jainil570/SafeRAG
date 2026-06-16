"""
Unit tests for citation generation.
"""

import pytest
import json
from unittest.mock import MagicMock, patch

from app.services.llm_service import LLMService
from app.models.schemas import RankedChunk


class TestCitationExtraction:
    """Tests for citation extraction from chunk metadata."""

    def test_citations_from_ranked_chunks(self) -> None:
        """Should extract citations from ranked chunks with metadata."""
        service = LLMService()
        chunks = [
            {
                "text": "Paris is the capital of France.",
                "metadata": {
                    "source": "geography.pdf",
                    "page_numbers": "[1]",
                    "chunk_index": 0,
                },
                "rerank_score": 0.85,
            },
            {
                "text": "London is the capital of UK.",
                "metadata": {
                    "source": "geography.pdf",
                    "page_numbers": "[3, 4]",
                    "chunk_index": 2,
                },
                "rerank_score": 0.72,
            },
        ]

        citations = service._extract_citations(chunks)

        assert len(citations) == 2
        assert citations[0].source == "geography.pdf"
        assert citations[0].page == 1
        assert citations[0].relevance_score == 0.85
        assert citations[1].page == 3  # First page from list

    def test_citations_without_page_numbers(self) -> None:
        """Chunks without page numbers should have page=None."""
        service = LLMService()
        chunks = [
            {
                "text": "Some text content here.",
                "metadata": {
                    "source": "notes.txt",
                    "page_numbers": "[]",
                    "chunk_index": 0,
                },
                "rerank_score": 0.5,
            },
        ]

        citations = service._extract_citations(chunks)
        assert len(citations) == 1
        assert citations[0].page is None
        assert citations[0].source == "notes.txt"

    def test_citations_text_preview_truncation(self) -> None:
        """Long text should be truncated in preview."""
        service = LLMService()
        long_text = "A" * 200
        chunks = [
            {
                "text": long_text,
                "metadata": {"source": "doc.pdf", "page_numbers": "[1]", "chunk_index": 0},
                "rerank_score": 0.6,
            },
        ]

        citations = service._extract_citations(chunks)
        assert len(citations[0].text_preview) <= 154  # 150 chars + "..."
        assert citations[0].text_preview.endswith("...")

    def test_citations_fallback_filename(self) -> None:
        """Should fallback to 'filename' key if 'source' not in metadata."""
        service = LLMService()
        chunks = [
            {
                "text": "Content",
                "metadata": {"filename": "report.docx", "page_numbers": "[]", "chunk_index": 0},
                "rerank_score": 0.4,
            },
        ]

        citations = service._extract_citations(chunks)
        assert citations[0].source == "report.docx"

    def test_citations_empty_chunks(self) -> None:
        """Empty chunk list should produce empty citations."""
        service = LLMService()
        citations = service._extract_citations([])
        assert citations == []

    def test_citations_invalid_page_json(self) -> None:
        """Invalid page_numbers JSON should not crash."""
        service = LLMService()
        chunks = [
            {
                "text": "Content",
                "metadata": {"source": "doc.pdf", "page_numbers": "invalid", "chunk_index": 0},
                "rerank_score": 0.5,
            },
        ]

        citations = service._extract_citations(chunks)
        assert citations[0].page is None


class TestEvidenceContext:
    """Tests for evidence-based context building."""

    def test_context_includes_source_and_page(self) -> None:
        """Context should include source filename and page number."""
        service = LLMService()
        chunks = [
            {
                "text": "Important finding.",
                "metadata": {"source": "study.pdf", "page_numbers": "[5]"},
                "rerank_score": 0.8,
            },
        ]

        context = service._build_evidence_context(chunks)
        assert "Source: study.pdf" in context
        assert "Page: 5" in context
        assert "Important finding." in context

    def test_context_without_page(self) -> None:
        """Context without page numbers should only show source."""
        service = LLMService()
        chunks = [
            {
                "text": "Note content.",
                "metadata": {"source": "notes.txt", "page_numbers": "[]"},
                "rerank_score": 0.6,
            },
        ]

        context = service._build_evidence_context(chunks)
        assert "Source: notes.txt" in context
        assert "Page:" not in context

    def test_context_empty_chunks(self) -> None:
        """Empty chunks should return no-documents message."""
        service = LLMService()
        context = service._build_evidence_context([])
        assert "No relevant documents" in context
