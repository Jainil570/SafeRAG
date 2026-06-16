"""
Pydantic Response Models.

Defines the shape of outgoing API responses.
"""

from pydantic import BaseModel, Field


class UploadResponse(BaseModel):
    """Response after successful document upload."""

    document_id: str = Field(..., description="Unique document identifier.")
    filename: str = Field(..., description="Sanitized filename.")
    sha256: str = Field(..., description="SHA256 hash of the file content.")
    chunk_count: int = Field(..., description="Number of text chunks created.")
    message: str = Field(default="Document uploaded and processed successfully.")


class CitationResponse(BaseModel):
    """A single citation reference in a chat response."""

    source: str = Field(..., description="Source filename.")
    page: int | None = Field(default=None, description="Page number if available.")
    relevance_score: float = Field(default=0.0, description="Reranker relevance score.")
    text_preview: str = Field(default="", description="Truncated chunk text preview.")


class SafetyResponse(BaseModel):
    """Safety classification result from Llama Guard."""

    input_safe: bool = Field(default=True, description="Whether the input was classified as safe.")
    output_safe: bool = Field(default=True, description="Whether the output was classified as safe.")
    category: str | None = Field(default=None, description="Safety violation category if unsafe.")


class ChatResponse(BaseModel):
    """Response from the chat endpoint."""

    answer: str = Field(..., description="Generated answer from Qwen.")
    chunks_used: int = Field(..., description="Number of context chunks used.")
    model: str = Field(..., description="LLM model used for generation.")
    citations: list[CitationResponse] = Field(default_factory=list, description="Source citations.")
    confidence: float = Field(default=0.0, description="Confidence score (0.0 to 1.0).")
    safety: SafetyResponse = Field(default_factory=SafetyResponse, description="Safety classification.")


class ErrorResponse(BaseModel):
    """Standardized error response."""

    error: str = Field(..., description="Error message.")
    detail: str = Field(default="", description="Additional error details.")


class HealthResponse(BaseModel):
    """Health check response."""

    status: str = Field(default="healthy")
    version: str = Field(..., description="Application version.")


class SafeResponseSchema(BaseModel):
    """Schema enforced by Guardrails AI output validation."""

    answer: str = Field(..., description="The grounded answer to the user query.")
    citations: list[CitationResponse] = Field(default_factory=list, description="Citations used in the answer.")
    confidence: float = Field(..., description="Confidence score from 0.0 to 1.0.")
