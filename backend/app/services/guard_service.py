"""
Llama Guard Service.

Uses Llama Guard 3 via Ollama for input and output safety classification.
Classifies content against 14 safety categories (S1-S14).
"""

import httpx
from loguru import logger

from app.models.schemas import GuardResult


class GuardService:
    """Classifies input/output safety using Llama Guard 3 via Ollama."""

    def __init__(
        self,
        base_url: str = "http://localhost:11434",
        model: str = "llama-guard3:1b",
        enabled: bool = True,
    ) -> None:
        """
        Initialize the guard service.

        Args:
            base_url: Ollama server URL.
            model: Llama Guard model name in Ollama.
            enabled: Whether safety classification is active.
        """
        self._base_url = base_url.rstrip("/")
        self._model = model
        self._enabled = enabled

    @property
    def is_enabled(self) -> bool:
        return self._enabled

    def classify_input(self, user_message: str) -> GuardResult:
        """
        Classify whether a user's input message is safe.

        Args:
            user_message: The user's question/prompt.

        Returns:
            GuardResult with safety classification.
        """
        if not self._enabled:
            return GuardResult(is_safe=True)

        messages = [
            {"role": "user", "content": user_message},
        ]
        return self._classify(messages, context="input")

    def classify_output(
        self, user_message: str, assistant_response: str
    ) -> GuardResult:
        """
        Classify whether an assistant's response is safe.

        Args:
            user_message: The original user question.
            assistant_response: The generated response to check.

        Returns:
            GuardResult with safety classification.
        """
        if not self._enabled:
            return GuardResult(is_safe=True)

        messages = [
            {"role": "user", "content": user_message},
            {"role": "assistant", "content": assistant_response},
        ]
        return self._classify(messages, context="output")

    def _classify(self, messages: list[dict], context: str) -> GuardResult:
        """
        Send messages to Llama Guard for classification.

        Args:
            messages: Chat messages for Llama Guard to evaluate.
            context: 'input' or 'output' for logging.

        Returns:
            GuardResult.
        """
        url = f"{self._base_url}/api/chat"
        payload = {
            "model": self._model,
            "messages": messages,
            "stream": False,
        }

        try:
            with httpx.Client(timeout=30.0) as client:
                response = client.post(url, json=payload)
                response.raise_for_status()

            raw = response.json().get("message", {}).get("content", "").strip()
            return self._parse_response(raw, context)

        except httpx.ConnectError:
            logger.warning(
                "Cannot connect to Ollama for Llama Guard — allowing {} through",
                context,
            )
            return GuardResult(is_safe=True, raw_response="guard_unavailable")

        except httpx.HTTPStatusError as e:
            logger.warning(
                "Llama Guard HTTP error for {}: {} — allowing through",
                context,
                e.response.status_code,
            )
            return GuardResult(is_safe=True, raw_response=f"http_error_{e.response.status_code}")

        except Exception as e:
            logger.error("Llama Guard unexpected error for {}: {}", context, str(e))
            return GuardResult(is_safe=True, raw_response=f"error: {str(e)}")

    def _parse_response(self, raw: str, context: str) -> GuardResult:
        """
        Parse Llama Guard's response.

        Llama Guard returns either:
          - "safe" → content is safe
          - "unsafe\\nSX" → content violates category SX

        Args:
            raw: Raw text response from Llama Guard.
            context: 'input' or 'output' for logging.

        Returns:
            Parsed GuardResult.
        """
        raw_lower = raw.lower().strip()

        if raw_lower.startswith("safe"):
            logger.debug("Llama Guard: {} classified as SAFE", context)
            return GuardResult(is_safe=True, raw_response=raw)

        if raw_lower.startswith("unsafe"):
            # Extract category (e.g., "unsafe\nS2" → "S2")
            lines = raw.strip().split("\n")
            category = lines[1].strip() if len(lines) > 1 else "unknown"
            logger.warning(
                "Llama Guard: {} classified as UNSAFE (category: {})",
                context,
                category,
            )
            return GuardResult(
                is_safe=False,
                category=category,
                raw_response=raw,
            )

        # Ambiguous response — treat as safe but log
        logger.warning(
            "Llama Guard: ambiguous {} response '{}' — treating as safe",
            context,
            raw[:100],
        )
        return GuardResult(is_safe=True, raw_response=raw)
