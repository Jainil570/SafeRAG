"""
Text Chunking Service.

Splits extracted document text into overlapping chunks for embedding.
Phase 2: Added chunk_with_metadata() for page-aware chunking.
"""

from loguru import logger

from app.models.schemas import PageContent, ChunkMetadata


class ChunkingService:
    """Splits text into overlapping chunks using recursive character splitting."""

    _SEPARATORS: list[str] = ["\n\n", "\n", ". ", " ", ""]

    def __init__(self, chunk_size: int = 512, chunk_overlap: int = 50) -> None:
        """
        Initialize chunking service.

        Args:
            chunk_size: Maximum characters per chunk.
            chunk_overlap: Number of overlapping characters between consecutive chunks.
        """
        if chunk_overlap >= chunk_size:
            raise ValueError("chunk_overlap must be less than chunk_size")

        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    def chunk_text(self, text: str) -> list[str]:
        """
        Split text into overlapping chunks (Phase 1 backward compat).

        Args:
            text: Full document text to split.

        Returns:
            List of text chunks.
        """
        if not text.strip():
            return []

        chunks = self._recursive_split(text, self._SEPARATORS)
        merged = self._merge_with_overlap(chunks)

        logger.info(
            "Text chunked: {} characters → {} chunks (size={}, overlap={})",
            len(text),
            len(merged),
            self.chunk_size,
            self.chunk_overlap,
        )
        return merged

    def chunk_with_metadata(
        self, pages: list[PageContent], source: str = ""
    ) -> list[ChunkMetadata]:
        """
        Split pages into chunks preserving page number metadata.

        For PDFs, chunks respect page boundaries where possible.
        Each chunk tracks which page(s) its content came from.

        Args:
            pages: List of PageContent from parser.
            source: Source filename.

        Returns:
            List of ChunkMetadata with page tracking.
        """
        if not pages:
            return []

        all_chunks: list[ChunkMetadata] = []
        chunk_index = 0

        for page in pages:
            if not page.text.strip():
                continue

            # Split this page's text into chunks
            text_chunks = self._recursive_split(page.text, self._SEPARATORS)
            text_chunks = self._merge_with_overlap(text_chunks)

            page_nums = [page.page_number] if page.page_number is not None else []

            for text in text_chunks:
                all_chunks.append(ChunkMetadata(
                    text=text,
                    chunk_index=chunk_index,
                    page_numbers=page_nums,
                    source=page.source or source,
                ))
                chunk_index += 1

        logger.info(
            "Chunked {} pages → {} chunks (size={}, overlap={})",
            len(pages),
            len(all_chunks),
            self.chunk_size,
            self.chunk_overlap,
        )
        return all_chunks

    def _recursive_split(self, text: str, separators: list[str]) -> list[str]:
        """Recursively split text using the first working separator."""
        if len(text) <= self.chunk_size:
            return [text] if text.strip() else []

        for i, sep in enumerate(separators):
            if sep == "":
                return self._hard_split(text)

            if sep in text:
                parts = text.split(sep)
                result: list[str] = []
                current = ""

                for part in parts:
                    test_chunk = f"{current}{sep}{part}" if current else part

                    if len(test_chunk) <= self.chunk_size:
                        current = test_chunk
                    else:
                        if current.strip():
                            result.append(current.strip())
                        if len(part) > self.chunk_size:
                            result.extend(
                                self._recursive_split(part, separators[i + 1 :])
                            )
                            current = ""
                        else:
                            current = part

                if current.strip():
                    result.append(current.strip())

                return result

        return self._hard_split(text)

    def _hard_split(self, text: str) -> list[str]:
        """Force-split text at exact chunk_size boundaries."""
        chunks: list[str] = []
        start = 0
        while start < len(text):
            end = start + self.chunk_size
            chunk = text[start:end].strip()
            if chunk:
                chunks.append(chunk)
            start = end
        return chunks

    def _merge_with_overlap(self, chunks: list[str]) -> list[str]:
        """Apply overlap between consecutive chunks."""
        if len(chunks) <= 1:
            return chunks

        merged: list[str] = [chunks[0]]

        for i in range(1, len(chunks)):
            prev = chunks[i - 1]
            current = chunks[i]

            overlap_text = prev[-self.chunk_overlap :] if len(prev) > self.chunk_overlap else ""
            combined = f"{overlap_text} {current}".strip() if overlap_text else current

            if len(combined) > self.chunk_size + self.chunk_overlap:
                combined = combined[: self.chunk_size + self.chunk_overlap]

            merged.append(combined)

        return merged
