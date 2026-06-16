"""
Unit tests for EvidenceValidator.
"""

from app.security.evidence_validator import EvidenceValidator
from app.models.schemas import RankedChunk


def test_verify_confidence():
    validator = EvidenceValidator(min_confidence=0.3)
    assert validator.verify_confidence(0.5) is True
    assert validator.verify_confidence(0.3) is True
    assert validator.verify_confidence(0.2) is False


def test_verify_citations():
    validator = EvidenceValidator()
    # Mock retrieved chunks
    chunks = [
        RankedChunk(text="Revenue was $500k.", metadata={"source": "report.pdf", "page_numbers": [1, 2]}),
        RankedChunk(text="Staff is 50 people.", metadata={"source": "about.txt", "page_numbers": [1]})
    ]

    # Valid citation
    cit1 = [{"source": "report.pdf", "page": 1}]
    assert validator.verify_citations(cit1, chunks) is True

    # Citation with invalid page
    cit2 = [{"source": "report.pdf", "page": 5}]
    assert validator.verify_citations(cit2, chunks) is False

    # Citation with invalid source
    cit3 = [{"source": "other.pdf", "page": 1}]
    assert validator.verify_citations(cit3, chunks) is False


def test_verify_evidence_grounded():
    validator = EvidenceValidator()
    chunks = [
        RankedChunk(text="Revenue was 500 dollars in Paris.", metadata={"source": "doc.pdf"})
    ]

    # Grounded answer
    ans1 = "The revenue in Paris was 500 dollars."
    assert validator.verify_evidence(ans1, chunks) is True


def test_verify_evidence_hallucinated_number():
    validator = EvidenceValidator()
    chunks = [
        RankedChunk(text="Revenue was 500 dollars in Paris.", metadata={"source": "doc.pdf"})
    ]

    # Hallucinated number
    ans2 = "The revenue in Paris was 1000 dollars."
    assert validator.verify_evidence(ans2, chunks) is False


def test_verify_evidence_hallucinated_noun():
    validator = EvidenceValidator()
    chunks = [
        RankedChunk(text="Revenue was 500 dollars in Paris.", metadata={"source": "doc.pdf"})
    ]

    # Hallucinated proper noun
    ans3 = "The revenue in London was 500 dollars."
    assert validator.verify_evidence(ans3, chunks) is False
