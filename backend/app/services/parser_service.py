"""
Document Parser Service.

Extracts text content from PDF, DOCX, and TXT files.
Uses PyMuPDF for PDFs and python-docx for DOCX files.
Phase 2: Added parse_with_metadata() for page-level extraction.
"""

from pathlib import Path

import fitz  # PyMuPDF
from docx import Document as DocxDocument
from loguru import logger

from app.models.schemas import PageContent


class ParserError(Exception):
    """Raised when document parsing fails."""

    def __init__(self, message: str) -> None:
        self.message = message
        super().__init__(self.message)


class ParserService:
    """Extracts text from supported document formats."""

    # Map of extension to parser method
    _PARSERS: dict[str, str] = {
        ".pdf": "_parse_pdf",
        ".docx": "_parse_docx",
        ".txt": "_parse_txt",
    }

    def parse(self, file_path: Path) -> str:
        """
        Parse a document and extract its text content.

        Args:
            file_path: Path to the saved document file.

        Returns:
            Extracted text string.

        Raises:
            ParserError: If parsing fails or format is unsupported.
        """
        pages = self.parse_with_metadata(file_path)
        text = "\n\n".join(p.text for p in pages if p.text.strip())
        if not text.strip():
            raise ParserError("Document contains no extractable text.")
        return text

    def parse_with_metadata(self, file_path: Path) -> list[PageContent]:
        """
        Parse a document and extract text with page-level metadata.

        Args:
            file_path: Path to the saved document file.

        Returns:
            List of PageContent objects with text and page numbers.

        Raises:
            ParserError: If parsing fails or format is unsupported.
        """
        ext = file_path.suffix.lower()
        parser_method_name = self._PARSERS.get(ext)

        if parser_method_name is None:
            raise ParserError(f"Unsupported file format: {ext}")

        parser_method = getattr(self, parser_method_name)
        logger.info("Parsing document: {} (format: {})", file_path.name, ext)

        try:
            pages: list[PageContent] = parser_method(file_path)
        except ParserError:
            raise
        except Exception as e:
            logger.error("Failed to parse {}: {}", file_path.name, str(e))
            raise ParserError(f"Failed to parse document: {str(e)}") from e

        # Filter empty pages
        pages = [p for p in pages if p.text.strip()]

        if not pages:
            logger.warning("Document {} yielded no text content", file_path.name)
            raise ParserError("Document contains no extractable text.")

        total_chars = sum(len(p.text) for p in pages)
        logger.info(
            "Successfully parsed {}: {} pages, {} characters",
            file_path.name,
            len(pages),
            total_chars,
        )
        return pages

    def _parse_pdf(self, file_path: Path) -> list[PageContent]:
        """
        Extract text from a PDF file using PyMuPDF.
        Each page returns its own PageContent with page number.
        """
        pages: list[PageContent] = []

        with fitz.open(str(file_path)) as doc:
            for page_num, page in enumerate(doc, start=1):
                page_text = page.get_text("text")
                if page_text.strip():
                    pages.append(PageContent(
                        text=page_text,
                        page_number=page_num,
                        source=file_path.name,
                    ))
                    logger.debug(
                        "PDF page {}: {} chars extracted", page_num, len(page_text)
                    )

        return pages

    def _parse_docx(self, file_path: Path) -> list[PageContent]:
        """
        Extract text from a DOCX file using python-docx.
        DOCX does not have page numbers, returns as single PageContent.
        """
        doc = DocxDocument(str(file_path))
        paragraphs: list[str] = []

        for para in doc.paragraphs:
            if para.text.strip():
                paragraphs.append(para.text)

        if paragraphs:
            return [PageContent(
                text="\n\n".join(paragraphs),
                page_number=None,
                source=file_path.name,
            )]
        return []

    def _parse_txt(self, file_path: Path) -> list[PageContent]:
        """
        Read text from a plain text file.
        Returns as a single PageContent with no page number.
        """
        text = file_path.read_text(encoding="utf-8")
        if text.strip():
            return [PageContent(
                text=text,
                page_number=None,
                source=file_path.name,
            )]
        return []

    def parse_bytes(self, content: bytes, filename: str) -> str:
        """
        Parse document content directly from bytes.

        Writes to a temporary path, parses, then cleans up.
        Useful for testing without saving files permanently.

        Args:
            content: Raw file bytes.
            filename: Original filename (used to determine format).

        Returns:
            Extracted text string.
        """
        import tempfile

        ext = Path(filename).suffix.lower()
        with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tmp:
            tmp.write(content)
            tmp_path = Path(tmp.name)

        try:
            return self.parse(tmp_path)
        finally:
            tmp_path.unlink(missing_ok=True)
