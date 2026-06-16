"""
PII (Personally Identifiable Information) Service.

Uses Microsoft Presidio to detect and mask PII (names, emails, phone numbers,
SSNs, credit cards, IP addresses) in text. Falls back to regex-based masking if
spaCy/Presidio engines fail to load.
"""

import re
from loguru import logger

# Fallback regex patterns in case Presidio is unavailable
FALLBACK_PII_PATTERNS = {
    "EMAIL_ADDRESS": r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b",
    "PHONE_NUMBER": r"\b(?:\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b",
    "US_SSN": r"\b\d{3}-\d{2}-\d{4}\b",
    "CREDIT_CARD": r"\b(?:\d{4}[-\s]?){3}\d{4}\b",
    "IP_ADDRESS": r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b",
}


class PIIService:
    """Detects and masks Personally Identifiable Information using Presidio or regex fallbacks."""

    def __init__(self, enabled: bool = True) -> None:
        self.enabled = enabled
        self.analyzer = None
        self.anonymizer = None
        self.use_fallback = False

        if not enabled:
            return

        try:
            from presidio_analyzer import AnalyzerEngine, NlpEngineProvider
            from presidio_anonymizer import AnonymizerEngine

            # Configure the Spacy NLP engine to use en_core_web_sm (downloaded local model)
            configuration = {
                "nlp_engine_name": "spacy",
                "models": [{"project_name": "spacy", "model_name": "en_core_web_sm"}],
            }

            provider = NlpEngineProvider(nlp_configuration=configuration)
            nlp_engine = provider.create_engine()

            self.analyzer = AnalyzerEngine(nlp_engine=nlp_engine)
            self.anonymizer = AnonymizerEngine()
            logger.info("Presidio PII service successfully initialized with en_core_web_sm")
        except Exception as e:
            logger.warning("Failed to initialize Presidio NLP engine: {}. Falling back to Regex PII masking.", str(e))
            self.use_fallback = True

    def mask(self, text: str) -> str:
        """
        Mask PII entities in text. E.g., replaces names with <PERSON> and emails with <EMAIL_ADDRESS>.
        """
        if not self.enabled or not text:
            return text

        if self.use_fallback:
            return self._mask_fallback(text)

        try:
            results = self.analyzer.analyze(
                text=text,
                language="en",
                entities=["PERSON", "EMAIL_ADDRESS", "PHONE_NUMBER", "CREDIT_CARD", "US_SSN", "IP_ADDRESS", "LOCATION"]
            )
            
            if not results:
                return text

            anonymized = self.anonymizer.anonymize(
                text=text,
                analyzer_results=results
            )
            return anonymized.text
        except Exception as e:
            logger.error("Presidio anonymization failed: {}. Running regex fallback.", str(e))
            return self._mask_fallback(text)

    def _mask_fallback(self, text: str) -> str:
        """Fallback regex PII masking."""
        masked_text = text
        for entity, pattern in FALLBACK_PII_PATTERNS.items():
            masked_text = re.sub(pattern, f"<{entity}>", masked_text)
        return masked_text
