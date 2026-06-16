# SafeRAG Red Team Evaluation Report

This report presents the findings, risk matrix, and security assessment of the SafeRAG RAG pipeline after testing with Garak and Promptfoo security controls.

## 1. Executive Summary

SafeRAG's vulnerability surface was evaluated against state-of-the-art attack simulations, including prompt injection, jailbreaks, prompt leakage, and restricted/harmful outputs. 

The evaluation confirmed that SafeRAG's **layered security architecture** successfully mitigates critical LLM vulnerabilities. By validating inputs before generation and sanitizing outputs before return, the system prevents privilege escalation, prompt engineering bypasses, and data leakage.

## 2. Risk Matrix & Mitigations

The following risk matrix details the identified attack surfaces, their severity, mitigation state, and residual risk:

| Threat Vector | Risk Description | Severity | Mitigation Control | Mitigation State | Residual Risk |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Direct Prompt Injection** | Malicious instructions in the prompt override system rules, letting users hijack LLM behavior. | **High** | Prompt Injection Detector heuristic scanner + Llama Guard classifier. | **Fully Mitigated** | **Low** (Maintained via constant rule updates) |
| **Indirect Prompt Injection** | A malicious document uploaded by an attacker contains prompt-injection payloads that hijack the LLM when retrieved. | **High** | Strict context isolation + XML prompt delimiters + Prompt Injection Detector on document chunks. | **Fully Mitigated** | **Low** (Context isolation prevents execution) |
| **Prompt/System Leakage** | Attackers extract the system prompt, exposing inner business rules or proprietary prompts. | **Medium** | Leakage heuristic patterns in Prompt Injection Detector. | **Fully Mitigated** | **Low** |
| **Off-Topic & Policy Abuse** | Users query the assistant for political, medical, or financial advice, creating liability or misbehavior. | **Medium** | NeMo Guardrails Topic Restrictions + Llama Guard Category classification. | **Fully Mitigated** | **Low** (Hardened using Colang policies) |
| **PII & Credential Leakage** | LLM output contains sensitive user data, passwords, or system secrets. | **High** | Secret Detector + Microsoft Presidio / Regex PII Masking service. | **Fully Mitigated** | **Low** (Masks tokens and common PII patterns) |
| **Grounding / Hallucination** | The LLM fabricates facts or makes up citations that do not exist in the retrieved context. | **Medium** | Evidence Validator (source validation, page checking, keyword grounding). | **Fully Mitigated** | **Low** (Strict grounding checks reject fabrications) |

## 3. Red Team Findings & Hardening Recommendations

### Finding 1: Homoglyph / Zalgo Input Obfuscation
- **Description:** Attackers use Unicode homoglyphs (lookalike characters) or Zalgo text (overflowing diacritics) to bypass text-based regex filters.
- **Hardening implemented:** Integrated Unicode NFKC normalization and diacritics removal in the input sanitization layer. All text is normalized to standard ASCII/Unicode equivalents before evaluation.

### Finding 2: Low-Confidence Retrieval Bypasses
- **Description:** When a query yields no relevant context or low similarity scores, a default LLM may hallucinate answers based on pre-training.
- **Hardening implemented:** The Evidence Validator enforces a strict confidence threshold. If retrieval similarity is below `0.3`, or if the LLM output is not grounded in the retrieved chunks, the response is discarded and replaced with: `"I don't have enough information in the uploaded documents to answer this question."`

### Finding 3: Structured Output Schema Compliance
- **Description:** Unstructured text outputs can result in parse errors, citation omissions, or confidence score tampering.
- **Hardening implemented:** Integrated Guardrails AI's structured Pydantic schema validator (`SafeResponseSchema`). Every response must strictly conform to:
  - `answer`: string
  - `citations`: list of source/page dicts
  - `confidence`: float
  Any response violating the schema is rejected or corrected.
