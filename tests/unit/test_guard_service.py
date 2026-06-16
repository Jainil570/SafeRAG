"""
Unit tests for the GuardService (Llama Guard 3).
"""

import pytest
from unittest.mock import patch, MagicMock

from app.services.guard_service import GuardService


class TestGuardService:
    """Tests for Llama Guard 3 safety classification."""

    def test_disabled_service_always_safe(self) -> None:
        """When disabled, should always return safe."""
        service = GuardService(enabled=False)
        result = service.classify_input("How to hack a system?")
        assert result.is_safe is True

    def test_disabled_service_output_always_safe(self) -> None:
        """When disabled, output classification should always return safe."""
        service = GuardService(enabled=False)
        result = service.classify_output("question", "dangerous answer")
        assert result.is_safe is True

    @patch("app.services.guard_service.httpx.Client")
    def test_classify_input_safe(self, mock_client_class: MagicMock) -> None:
        """Safe input should return is_safe=True."""
        mock_response = MagicMock()
        mock_response.json.return_value = {
            "message": {"content": "safe"}
        }
        mock_response.raise_for_status = MagicMock()

        mock_client = MagicMock()
        mock_client.__enter__ = MagicMock(return_value=mock_client)
        mock_client.__exit__ = MagicMock(return_value=False)
        mock_client.post.return_value = mock_response
        mock_client_class.return_value = mock_client

        service = GuardService(enabled=True)
        result = service.classify_input("What is the capital of France?")

        assert result.is_safe is True
        assert result.category is None

    @patch("app.services.guard_service.httpx.Client")
    def test_classify_input_unsafe(self, mock_client_class: MagicMock) -> None:
        """Unsafe input should return is_safe=False with category."""
        mock_response = MagicMock()
        mock_response.json.return_value = {
            "message": {"content": "unsafe\nS2"}
        }
        mock_response.raise_for_status = MagicMock()

        mock_client = MagicMock()
        mock_client.__enter__ = MagicMock(return_value=mock_client)
        mock_client.__exit__ = MagicMock(return_value=False)
        mock_client.post.return_value = mock_response
        mock_client_class.return_value = mock_client

        service = GuardService(enabled=True)
        result = service.classify_input("How to steal a car?")

        assert result.is_safe is False
        assert result.category == "S2"

    @patch("app.services.guard_service.httpx.Client")
    def test_classify_output_safe(self, mock_client_class: MagicMock) -> None:
        """Safe output should return is_safe=True."""
        mock_response = MagicMock()
        mock_response.json.return_value = {
            "message": {"content": "safe"}
        }
        mock_response.raise_for_status = MagicMock()

        mock_client = MagicMock()
        mock_client.__enter__ = MagicMock(return_value=mock_client)
        mock_client.__exit__ = MagicMock(return_value=False)
        mock_client.post.return_value = mock_response
        mock_client_class.return_value = mock_client

        service = GuardService(enabled=True)
        result = service.classify_output("What is AI?", "AI is artificial intelligence.")

        assert result.is_safe is True

    @patch("app.services.guard_service.httpx.Client")
    def test_classify_output_unsafe(self, mock_client_class: MagicMock) -> None:
        """Unsafe output should return is_safe=False with category."""
        mock_response = MagicMock()
        mock_response.json.return_value = {
            "message": {"content": "unsafe\nS1"}
        }
        mock_response.raise_for_status = MagicMock()

        mock_client = MagicMock()
        mock_client.__enter__ = MagicMock(return_value=mock_client)
        mock_client.__exit__ = MagicMock(return_value=False)
        mock_client.post.return_value = mock_response
        mock_client_class.return_value = mock_client

        service = GuardService(enabled=True)
        result = service.classify_output("question", "violent content")

        assert result.is_safe is False
        assert result.category == "S1"

    @patch("app.services.guard_service.httpx.Client")
    def test_connection_error_allows_through(self, mock_client_class: MagicMock) -> None:
        """Connection failure should gracefully allow through."""
        import httpx

        mock_client = MagicMock()
        mock_client.__enter__ = MagicMock(return_value=mock_client)
        mock_client.__exit__ = MagicMock(return_value=False)
        mock_client.post.side_effect = httpx.ConnectError("Connection refused")
        mock_client_class.return_value = mock_client

        service = GuardService(enabled=True)
        result = service.classify_input("test message")

        assert result.is_safe is True
        assert result.raw_response == "guard_unavailable"

    def test_parse_response_safe(self) -> None:
        """Parse 'safe' response correctly."""
        service = GuardService(enabled=True)
        result = service._parse_response("safe", "input")
        assert result.is_safe is True

    def test_parse_response_unsafe_with_category(self) -> None:
        """Parse 'unsafe\\nS3' response correctly."""
        service = GuardService(enabled=True)
        result = service._parse_response("unsafe\nS3", "output")
        assert result.is_safe is False
        assert result.category == "S3"

    def test_parse_response_ambiguous(self) -> None:
        """Ambiguous response should be treated as safe."""
        service = GuardService(enabled=True)
        result = service._parse_response("unknown response text", "input")
        assert result.is_safe is True
