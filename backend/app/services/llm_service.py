"""
LLM Service.

Integrates with Ollama to generate evidence-based answers using Qwen2.5.
Phase 2: Strict evidence-based prompting with citations and confidence.
"""

import json

import httpx
from loguru import logger

from app.models.schemas import RankedChunk, Citation, LLMResult


class LLMServiceError(Exception):
    """Raised when LLM generation fails."""

    def __init__(self, message: str) -> None:
        self.message = message
        super().__init__(self.message)


class LLMService:
    """Generates evidence-based answers using Ollama-hosted Qwen model."""

    SYSTEM_PROMPT = (
        "You are SafeRAG, a precise document question-answering assistant. "
        "You MUST follow these rules strictly:\n\n"
        "1. Answer ONLY using information from the provided context chunks.\n"
        "2. For EVERY claim you make, cite the source using the format "
        "[Source: filename, Page X] or [Source: filename] if no page number is available.\n"
        "3. If the context does NOT contain enough information to answer the question, "
        "respond EXACTLY with: \"I don't have enough information in the uploaded documents "
        "to answer this question.\"\n"
        "4. Do NOT use any prior knowledge. Do NOT make up or infer information "
        "beyond what is explicitly stated in the context.\n"
        "5. Be concise, accurate, and directly address the question.\n"
        "6. If multiple sources agree, cite all of them.\n"
    )

    def __init__(
        self,
        base_url: str = "http://localhost:11434",
        model: str = "qwen2.5:7b-instruct-q4_K_M",
        temperature: float = 0.1,
        max_tokens: int = 2048,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._model = model
        self._temperature = temperature
        self._max_tokens = max_tokens

    @property
    def model_name(self) -> str:
        return self._model

    def generate(self, question: str, context_chunks: list[dict]) -> str:
        """
        Generate an answer (Phase 1 backward-compatible interface).

        Args:
            question: User's question.
            context_chunks: List of dicts with text, metadata, distance.

        Returns:
            Answer string.
        """
        result = self.generate_with_citations(question, context_chunks)
        return result.answer

    def generate_with_citations(
        self,
        question: str,
        context_chunks: list[dict | RankedChunk],
        confidence: float = 0.0,
        confidence_threshold: float = 0.3,
    ) -> LLMResult:
        """
        Generate an evidence-based answer with citations.

        If confidence is below threshold, returns insufficient evidence message
        without calling the LLM.

        Args:
            question: User's question.
            context_chunks: Chunks (dicts or RankedChunks) with text and metadata.
            confidence: Pre-calculated confidence score.
            confidence_threshold: Minimum confidence to attempt generation.

        Returns:
            LLMResult with answer, citations, and confidence.
        """
        # Normalize chunks to dicts
        normalized = self._normalize_chunks(context_chunks)

        # Check if we have sufficient evidence
        if not normalized or confidence < confidence_threshold:
            logger.info(
                "Insufficient evidence (confidence={:.3f}, threshold={:.3f}, chunks={})",
                confidence,
                confidence_threshold,
                len(normalized),
            )
            return LLMResult(
                answer=(
                    "I don't have enough information in the uploaded documents "
                    "to answer this question."
                ),
                citations=[],
                confidence=confidence,
                chunks_used=0,
            )

        # Build prompt and generate
        context = self._build_evidence_context(normalized)
        
        # Use PromptIsolator to encapsulate context and query inside XML tags and escape any breakout inputs (Phase 3)
        from app.security.prompt_isolator import PromptIsolator
        isolator = PromptIsolator()
        messages = isolator.format_safe_prompt(self.SYSTEM_PROMPT, context, question)

        logger.info(
            "Generating answer: model={}, chunks={}, confidence={:.3f}",
            self._model,
            len(normalized),
            confidence,
        )

        try:
            answer = self._call_ollama_chat(messages)
            citations = self._extract_citations(normalized)

            logger.info("Answer generated ({} chars, {} citations)", len(answer), len(citations))
            return LLMResult(
                answer=answer,
                citations=citations,
                confidence=confidence,
                chunks_used=len(normalized),
            )
        except Exception as e:
            logger.error("LLM generation failed: {}", str(e))
            raise LLMServiceError(f"Failed to generate answer: {str(e)}") from e

    def _normalize_chunks(self, chunks: list[dict | RankedChunk]) -> list[dict]:
        """Convert RankedChunks or dicts to uniform dict format."""
        result: list[dict] = []
        for chunk in chunks:
            if isinstance(chunk, RankedChunk):
                result.append({
                    "text": chunk.text,
                    "metadata": chunk.metadata,
                    "distance": chunk.distance,
                    "rerank_score": chunk.rerank_score,
                })
            elif isinstance(chunk, dict):
                result.append(chunk)
        return result

    def _build_evidence_context(self, chunks: list[dict]) -> str:
        """Build numbered context with source attribution for evidence-based answering."""
        if not chunks:
            return "No relevant documents found."

        parts: list[str] = []
        for i, chunk in enumerate(chunks, start=1):
            text = chunk.get("text", "")
            meta = chunk.get("metadata", {})
            source = meta.get("source", meta.get("filename", "unknown"))

            # Parse page numbers
            page_nums_raw = meta.get("page_numbers", "[]")
            try:
                page_nums = json.loads(page_nums_raw) if isinstance(page_nums_raw, str) else page_nums_raw
            except (json.JSONDecodeError, TypeError):
                page_nums = []

            # Build header
            if page_nums:
                page_str = ", ".join(str(p) for p in page_nums)
                header = f"[Chunk {i} | Source: {source} | Page: {page_str}]"
            else:
                header = f"[Chunk {i} | Source: {source}]"

            # Include relevance score if available
            score = chunk.get("rerank_score", 0.0)
            if score:
                header += f" (relevance: {score:.3f})"

            parts.append(f"{header}\n{text}")

        return "\n\n---\n\n".join(parts)

    def _build_prompt(self, question: str, context: str) -> str:
        """Build the evidence-based prompt."""
        return (
            f"Context (use ONLY this information to answer):\n\n"
            f"{context}\n\n"
            f"---\n\n"
            f"Question: {question}\n\n"
            f"Instructions: Answer based ONLY on the context above. "
            f"Cite your sources using [Source: filename, Page X] format. "
            f"If the context doesn't contain the answer, say so clearly."
        )

    def _extract_citations(self, chunks: list[dict]) -> list[Citation]:
        """Extract citation objects from chunk metadata."""
        citations: list[Citation] = []
        for chunk in chunks:
            meta = chunk.get("metadata", {})
            source = meta.get("source", meta.get("filename", "unknown"))

            page_nums_raw = meta.get("page_numbers", "[]")
            try:
                page_nums = json.loads(page_nums_raw) if isinstance(page_nums_raw, str) else page_nums_raw
            except (json.JSONDecodeError, TypeError):
                page_nums = []

            page = page_nums[0] if page_nums else None
            text = chunk.get("text", "")

            citations.append(Citation(
                source=source,
                page=page,
                chunk_index=meta.get("chunk_index", 0),
                relevance_score=chunk.get("rerank_score", 0.0),
                text_preview=text[:150] + "..." if len(text) > 150 else text,
            ))
        return citations

    def _call_ollama(self, prompt: str) -> str:
        """Call Ollama API for text generation."""
        url = f"{self._base_url}/api/generate"
        payload = {
            "model": self._model,
            "prompt": prompt,
            "system": self.SYSTEM_PROMPT,
            "stream": False,
            "options": {"temperature": self._temperature, "num_predict": self._max_tokens},
        }
        try:
            with httpx.Client(timeout=120.0) as client:
                response = client.post(url, json=payload)
                response.raise_for_status()
                return response.json().get("response", "").strip()
        except httpx.ConnectError:
            raise LLMServiceError(f"Cannot connect to Ollama at {self._base_url}")
        except httpx.HTTPStatusError as e:
            raise LLMServiceError(f"Ollama HTTP {e.response.status_code}: {e.response.text}")
        except Exception as e:
            raise LLMServiceError(f"Unexpected error: {str(e)}")

    def _call_ollama_chat(self, messages: list[dict]) -> str:
        """Call Ollama chat endpoint with role messages."""
        url = f"{self._base_url}/api/chat"
        payload = {
            "model": self._model,
            "messages": messages,
            "stream": False,
            "options": {"temperature": self._temperature, "num_predict": self._max_tokens},
        }
        try:
            with httpx.Client(timeout=120.0) as client:
                response = client.post(url, json=payload)
                response.raise_for_status()
                message_out = response.json().get("message", {})
                return message_out.get("content", "").strip()
        except httpx.ConnectError:
            raise LLMServiceError(f"Cannot connect to Ollama at {self._base_url}")
        except httpx.HTTPStatusError as e:
            raise LLMServiceError(f"Ollama HTTP {e.response.status_code}: {e.response.text}")
        except Exception as e:
            raise LLMServiceError(f"Unexpected error: {str(e)}")

    def stream_chat_tokens(self, messages: list[dict]):
        """Stream chat response tokens from Ollama."""
        url = f"{self._base_url}/api/chat"
        payload = {
            "model": self._model,
            "messages": messages,
            "stream": True,
            "options": {"temperature": self._temperature, "num_predict": self._max_tokens},
        }
        try:
            # Note: Using client.stream yields chunked response
            with httpx.Client(timeout=120.0) as client:
                with client.stream("POST", url, json=payload) as r:
                    r.raise_for_status()
                    for line in r.iter_lines():
                        if line:
                            chunk = json.loads(line)
                            content = chunk.get("message", {}).get("content", "")
                            if content:
                                yield content
        except Exception as e:
            logger.error("Ollama streaming failed: {}", str(e))
            raise LLMServiceError(f"Streaming failed: {str(e)}")

