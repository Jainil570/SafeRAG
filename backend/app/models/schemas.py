"""
Shared Data Schemas.

Dataclasses used across services for structured data passing.
These are internal models, not API request/response models.
"""

from dataclasses import dataclass, field


@dataclass
class PageContent:
    """Represents extracted text from a single page or section of a document."""

    text: str
    page_number: int | None = None
    source: str = ""


@dataclass
class ChunkMetadata:
    """A text chunk with associated metadata for vector storage."""

    text: str
    chunk_index: int
    page_numbers: list[int] = field(default_factory=list)
    source: str = ""


@dataclass
class RankedChunk:
    """A retrieved chunk after reranking with a relevance score."""

    text: str
    metadata: dict = field(default_factory=dict)
    distance: float = 0.0
    rerank_score: float = 0.0


@dataclass
class Citation:
    """A citation reference to a source document."""

    source: str
    page: int | None = None
    chunk_index: int = 0
    relevance_score: float = 0.0
    text_preview: str = ""


@dataclass
class GuardResult:
    """Result from Llama Guard safety classification."""

    is_safe: bool = True
    category: str | None = None
    raw_response: str = ""


@dataclass
class LLMResult:
    """Structured result from LLM generation."""

    answer: str = ""
    citations: list[Citation] = field(default_factory=list)
    confidence: float = 0.0
    chunks_used: int = 0
