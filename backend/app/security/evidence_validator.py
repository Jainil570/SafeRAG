"""
Evidence and Citation Validator.

Verifies that the generated response is grounded in the retrieved context
and that the citations and confidence scores are correct.
"""

from typing import Any
import re
from loguru import logger


class EvidenceValidator:
    """Verifies grounding, citations, and confidence scores of generated answers."""

    def __init__(self, min_confidence: float = 0.3) -> None:
        self.min_confidence = min_confidence

    def verify_confidence(self, confidence: float) -> bool:
        """
        Ensures the confidence score meets the minimum threshold.
        """
        if confidence < self.min_confidence:
            logger.warning("Confidence score {} is below threshold {}", confidence, self.min_confidence)
            return False
        return True

    def verify_citations(self, citations: list[Any], retrieved_chunks: list[Any]) -> bool:
        """
        Cross-checks that all cited sources and pages are present in the retrieved chunks.
        """
        if not citations:
            return True

        # Extract available source-page pairs from retrieved chunks
        allowed_sources = set()
        for chunk in retrieved_chunks:
            # chunk can be a RankedChunk or database metadata
            meta = getattr(chunk, "metadata", {}) or {}
            source = meta.get("source", "")
            pages = meta.get("page_numbers", [])
            
            # Add base source
            allowed_sources.add(source)
            # Add page-specific mappings
            if isinstance(pages, list):
                for p in pages:
                    allowed_sources.add(f"{source}:{p}")
            elif isinstance(pages, (int, float)):
                allowed_sources.add(f"{source}:{int(pages)}")

        # Verify each citation
        for cit in citations:
            if hasattr(cit, "get"):
                source = cit.get("source")
                page = cit.get("page")
            else:
                source = getattr(cit, "source", None)
                page = getattr(cit, "page", None)
            
            # Check source match
            if not source:
                logger.warning("Citation missing source filename")
                return False

            if source not in allowed_sources:
                logger.warning("Cited source '{}' was not in retrieved documents", source)
                return False

            if page is not None:
                key = f"{source}:{page}"
                if key not in allowed_sources:
                    logger.warning("Cited source page '{}' was not in retrieved page chunks", key)
                    return False

        return True

    def verify_evidence(self, answer: str, retrieved_chunks: list[Any]) -> bool:
        """
        Verifies that the answer does not contain hallucinated numbers or key proper nouns
        that are completely absent from the retrieved chunks.
        """
        if not answer or not retrieved_chunks:
            return True

        # Combine all retrieved chunk text
        combined_chunks = " ".join([getattr(c, "text", "").lower() for c in retrieved_chunks])
        
        # 1. Extract all numbers from the answer
        numbers = re.findall(r"\b\d+(?:\.\d+)?\b", answer)
        for num in numbers:
            # Skip common short/year numbers if needed, or check presence
            if num not in combined_chunks:
                logger.warning("Potential number hallucination: '{}' found in answer but not in context", num)
                return False

        # 2. Extract potential proper nouns (capitalized words not starting a sentence)
        tokens = answer.split()
        for idx, token in enumerate(tokens):
            clean_word = re.sub(r"[^\w]", "", token)
            if not clean_word or not clean_word[0].isupper():
                continue
            
            # Check if this word starts a sentence
            is_start = (idx == 0)
            if idx > 0:
                prev_token = tokens[idx - 1]
                if prev_token.strip().endswith((".", "!", "?")):
                    is_start = True

            if not is_start:
                word_lower = clean_word.lower()
                if word_lower not in combined_chunks:
                    if word_lower in ["i", "assistant", "document", "documents", "pdf", "docx", "txt", "company"]:
                        continue
                    logger.warning("Potential entity hallucination: '{}' found in answer but not in context", clean_word)
                    return False

        return True
