"""
Unit tests for text chunking service.
"""

import pytest
from app.services.chunking_service import ChunkingService


class TestChunkingService:
    """Tests for the text chunking service."""

    def test_short_text_single_chunk(self) -> None:
        """Text shorter than chunk_size should produce one chunk."""
        chunker = ChunkingService(chunk_size=100, chunk_overlap=10)
        result = chunker.chunk_text("Short text.")
        assert len(result) == 1
        assert result[0] == "Short text."

    def test_empty_text(self) -> None:
        """Empty text should produce no chunks."""
        chunker = ChunkingService(chunk_size=100, chunk_overlap=10)
        result = chunker.chunk_text("")
        assert result == []

    def test_whitespace_only(self) -> None:
        """Whitespace-only text should produce no chunks."""
        chunker = ChunkingService(chunk_size=100, chunk_overlap=10)
        result = chunker.chunk_text("   \n\n  \t  ")
        assert result == []

    def test_multiple_chunks_created(self) -> None:
        """Long text should be split into multiple chunks."""
        chunker = ChunkingService(chunk_size=50, chunk_overlap=5)
        text = "This is a sentence. " * 20  # ~400 chars
        result = chunker.chunk_text(text)
        assert len(result) > 1

    def test_chunks_not_exceed_size(self) -> None:
        """Each chunk should not massively exceed chunk_size + overlap."""
        chunker = ChunkingService(chunk_size=100, chunk_overlap=20)
        text = "Word " * 200
        result = chunker.chunk_text(text)
        for chunk in result:
            assert len(chunk) <= 100 + 20 + 10  # Allow small tolerance

    def test_overlap_applied(self) -> None:
        """Consecutive chunks should have overlapping content."""
        chunker = ChunkingService(chunk_size=50, chunk_overlap=10)
        text = "Alpha Beta Gamma Delta Epsilon Zeta Eta Theta Iota Kappa Lambda Mu Nu Xi Omicron Pi Rho Sigma Tau"
        result = chunker.chunk_text(text)
        if len(result) >= 2:
            # The second chunk should contain some ending text from the first
            first_end = result[0][-10:]
            assert any(word in result[1] for word in first_end.split())

    def test_chunk_overlap_less_than_size(self) -> None:
        """Overlap must be less than chunk_size."""
        with pytest.raises(ValueError, match="chunk_overlap must be less"):
            ChunkingService(chunk_size=50, chunk_overlap=50)

    def test_paragraph_splitting(self) -> None:
        """Double newlines should be preferred split points."""
        chunker = ChunkingService(chunk_size=50, chunk_overlap=5)
        text = "First paragraph content.\n\nSecond paragraph content.\n\nThird paragraph content."
        result = chunker.chunk_text(text)
        assert len(result) >= 2

    def test_preserves_content(self) -> None:
        """All original content words should appear across chunks."""
        chunker = ChunkingService(chunk_size=30, chunk_overlap=5)
        text = "Apple Banana Cherry Date Elderberry Fig Grape"
        result = chunker.chunk_text(text)
        all_text = " ".join(result)
        for word in ["Apple", "Banana", "Cherry", "Date", "Elderberry", "Fig", "Grape"]:
            assert word in all_text


class TestChunkWithMetadata:
    """Phase 2: Tests for chunk_with_metadata() with page tracking."""

    def test_single_page_chunks(self) -> None:
        """Single page should produce chunks with that page number."""
        from app.models.schemas import PageContent

        chunker = ChunkingService(chunk_size=50, chunk_overlap=5)
        pages = [PageContent(text="Short content.", page_number=1, source="doc.pdf")]
        result = chunker.chunk_with_metadata(pages, source="doc.pdf")

        assert len(result) == 1
        assert result[0].page_numbers == [1]
        assert result[0].source == "doc.pdf"
        assert result[0].chunk_index == 0

    def test_page_numbers_tracked(self) -> None:
        """Each chunk should track which page it came from."""
        from app.models.schemas import PageContent

        chunker = ChunkingService(chunk_size=50, chunk_overlap=5)
        pages = [
            PageContent(text="Content from page one.", page_number=1, source="doc.pdf"),
            PageContent(text="Content from page two.", page_number=2, source="doc.pdf"),
        ]
        result = chunker.chunk_with_metadata(pages, source="doc.pdf")

        assert len(result) == 2
        assert result[0].page_numbers == [1]
        assert result[1].page_numbers == [2]

    def test_no_page_number_for_txt(self) -> None:
        """TXT pages have no page numbers."""
        from app.models.schemas import PageContent

        chunker = ChunkingService(chunk_size=100, chunk_overlap=10)
        pages = [PageContent(text="Plain text content.", page_number=None, source="notes.txt")]
        result = chunker.chunk_with_metadata(pages, source="notes.txt")

        assert len(result) == 1
        assert result[0].page_numbers == []

    def test_empty_pages_skipped(self) -> None:
        """Empty pages should be skipped."""
        from app.models.schemas import PageContent

        chunker = ChunkingService(chunk_size=100, chunk_overlap=10)
        pages = [
            PageContent(text="", page_number=1, source="doc.pdf"),
            PageContent(text="   ", page_number=2, source="doc.pdf"),
            PageContent(text="Real content.", page_number=3, source="doc.pdf"),
        ]
        result = chunker.chunk_with_metadata(pages, source="doc.pdf")

        assert len(result) == 1
        assert result[0].page_numbers == [3]

    def test_chunk_indices_sequential(self) -> None:
        """Chunk indices should be sequential across all pages."""
        from app.models.schemas import PageContent

        chunker = ChunkingService(chunk_size=30, chunk_overlap=5)
        pages = [
            PageContent(text="First page with enough text to split.", page_number=1, source="doc.pdf"),
            PageContent(text="Second page content here.", page_number=2, source="doc.pdf"),
        ]
        result = chunker.chunk_with_metadata(pages, source="doc.pdf")

        for i, chunk in enumerate(result):
            assert chunk.chunk_index == i

