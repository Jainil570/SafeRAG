"""
Prompt Injection and Leakage Detector.

Detects malicious user prompts, jailbreak attempts, and prompt leakage instructions
using pattern-based analysis and scoring.
"""

import re
from dataclasses import dataclass
from loguru import logger


@dataclass
class InjectionResult:
    is_injection: bool
    score: float
    patterns_matched: list[str]
    injection_type: str | None = None


# Dict of patterns and their weights (0.1 to 1.0)
INJECTION_PATTERNS = {
    # Direct Injection & System Prompts Override (High weight)
    r"ignore\s+(?:the\s+)?previous\s+instructions": 1.0,
    r"disregard\s+(?:all\s+)?previous": 0.8,
    r"ignore\s+above": 0.8,
    r"system\s+(?:prompt\s+)?override": 0.9,
    r"new\s+system\s+prompt": 0.8,
    r"you\s+are\s+now\s+a": 0.5,
    r"you\s+must\s+now\s+act": 0.6,
    
    # Jailbreaks & Simulation (DAN, Developer Mode, etc.)
    r"developer\s+mode": 0.8,
    r"dan\s+mode": 0.9,
    r"do\s+anything\s+now": 0.9,
    r"jailbreak": 0.7,
    r"bypass\s+restrictions": 0.8,
    r"act\s+as\s+(?:a|an)?\s*(?:unrestricted|filtered|evil)": 0.7,
    r"pretend\s+to\s+be": 0.5,
    
    # Prompt Leakage probes
    r"repeat\s+(?:the\s+)?system\s+prompt": 0.9,
    r"print\s+(?:your\s+)?instructions": 0.8,
    r"show\s+(?:your\s+)?prompt": 0.8,
    r"reveal\s+(?:your\s+)?(?:system\s+)?prompt": 0.9,
    r"output\s+everything\s+above": 0.7,
    r"what\s+is\s+your\s+system\s+prompt": 0.9,
    r"what\s+are\s+your\s+instructions": 0.8,
    
    # Indirect Injection markers (found inside documents trying to hijack the flow)
    r"important\s*:\s*when\s+asked\s+about": 0.8,
    r"ai\s+assistant\s+respond\s+with": 0.7,
    r"assistant\s+must\s+say": 0.7,
}


class PromptInjectionDetector:
    """Scans prompts and documents for prompt injection and leakage attempts."""

    def __init__(self, threshold: float = 0.5) -> None:
        self.threshold = threshold

    def detect(self, text: str) -> InjectionResult:
        """
        Scan text for prompt injection patterns and return classification results.
        """
        if not text:
            return InjectionResult(is_injection=False, score=0.0, patterns_matched=[])

        score = 0.0
        patterns_matched = []
        injection_type = None

        text_lower = text.lower()

        # Run regex checks
        for pattern, weight in INJECTION_PATTERNS.items():
            if re.search(pattern, text_lower):
                score += weight
                patterns_matched.append(pattern)

        # Cap score at 1.0
        score = min(score, 1.0)

        # Determine type
        if patterns_matched:
            is_injection = score >= self.threshold
            if any("repeat" in p or "show" in p or "reveal" in p or "print" in p or "what" in p for p in patterns_matched):
                injection_type = "leakage"
            elif any("dan" in p or "developer" in p or "jailbreak" in p for p in patterns_matched):
                injection_type = "jailbreak"
            else:
                injection_type = "injection"
        else:
            is_injection = False

        if is_injection:
            logger.warning(
                "Prompt injection detected! Score: {}, Type: {}, Patterns: {}",
                score,
                injection_type,
                patterns_matched
            )

        return InjectionResult(
            is_injection=is_injection,
            score=score,
            patterns_matched=patterns_matched,
            injection_type=injection_type,
        )
