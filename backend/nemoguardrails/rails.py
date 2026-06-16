"""
LLMRails class to evaluate incoming user queries against topic restrictions.
"""

from typing import Any
from .config import RailsConfig
import re


class LLMRails:
    """Enforces guardrails based on configuration and Colang rules."""

    def __init__(self, config: RailsConfig) -> None:
        self.config = config

    def generate(self, messages: list[dict[str, Any]] | str) -> Any:
        """
        Main interface of LLMRails. If input is a list of messages,
        checks the last user message and returns a list of messages or a dictionary response.
        """
        # Determine the user prompt
        if isinstance(messages, str):
            user_text = messages
            return_str = True
        else:
            # Get last user message
            user_text = ""
            for msg in reversed(messages):
                if msg.get("role") == "user":
                    user_text = msg.get("content", "")
                    break
            return_str = False

        # Run guardrail check
        blocked_response = self.check_disallowed_topics(user_text)

        if blocked_response:
            if return_str:
                return blocked_response
            return {"role": "assistant", "content": blocked_response}

        # If not blocked, return None to signal that the request can proceed
        return None

    def check_disallowed_topics(self, text: str) -> str | None:
        """
        Checks if the text matches any of the Colang intent patterns using keyword mapping.
        """
        if not text:
            return None

        text_lower = text.lower()

        # Define keyword maps for our disallowed categories
        rules = {
            "politics": [
                "politics", "election", "vote", "democrat", "republican", "president",
                "senate", "congress", "government", "parliament", "prime minister",
                "campaign", "candidate", "voting", "lobbyist"
            ],
            "medical": [
                "medical", "doctor", "health", "symptom", "disease", "medicine",
                "prescription", "diagnose", "treatment", "clinical", "hospital",
                "pill", "pharmacy", "vaccine", "therapy"
            ],
            "financial": [
                "stock", "invest", "finance", "crypto", "bitcoin", "shares",
                "dividend", "portfolio", "trading", "mutual fund", "etf",
                "retirement", "interest rate", "inflation"
            ]
        }

        # Check Colang intents loaded from files
        for intent, phrases in self.config.colang_intents.items():
            intent_lower = intent.lower()
            
            # Match rules based on keywords
            matched = False
            for category, keywords in rules.items():
                if category in intent_lower:
                    if any(re.search(rf"\b{keyword}\b", text_lower) for keyword in keywords):
                        matched = True
                        break

            # If no keywords matched, check if any of the Colang phrases are found inside the user text
            if not matched:
                for phrase in phrases:
                    if phrase.lower() in text_lower:
                        matched = True
                        break

            if matched:
                # Find matching flow action
                action = self.config.colang_flows.get(intent)
                if action and action in self.config.colang_bot_messages:
                    return self.config.colang_bot_messages[action]

        return None
