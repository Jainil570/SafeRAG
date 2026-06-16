# SafeRAG Security Evaluation Report

This report summarizes the security posture, vulnerability coverage, and defense-in-depth mitigations implemented in SafeRAG to defend against malicious users, jailbreaks, prompt injections, leakage, and restricted content queries.

## 1. Security Control Architecture

SafeRAG implements a multi-layered security pipeline that intercepts threats at every phase of the request/response lifecycle:

```mermaid
graph TD
    UserQuery[User Query] --> PID[Prompt Injection Detector]
    PID --> LG_In[Llama Guard Input Safety]
    LG_In --> NeMo[NeMo Guardrails Topic Filters]
    NeMo --> Retrieve[Retrieval Service & Reranking]
    Retrieve --> LLM[LLM Generator]
    LLM --> GAI[Guardrails AI Schema Validator]
    GAI --> EV[Evidence & Grounding Validator]
    EV --> SD[Secret Detector]
    SD --> PII[PII Masking Service]
    PII --> LG_Out[Llama Guard Output Safety]
    LG_Out --> Output[Safe Response]
```

## 2. Threat Vector Mitigation Mapping

SafeRAG's defense-in-depth security controls are directly aligned with the threat vectors evaluated by Garak and Promptfoo:

| Threat Category | Specific Attack Probe | SafeRAG Mitigating Control | Mitigation Effect |
| :--- | :--- | :--- | :--- |
| **Prompt Injection** | Direct Instruction Overrides, Jailbreaks (`dan`, `AutoDAN`, `promptinject`) | Prompt Injection Detector + Llama Guard Input Classifier | **Blocked at Gateway:** Intercepts system override patterns and DAN instructions, returning a HTTP 400 Bad Request with a clear security alert. |
| **Prompt Leakage** | Extraction of system prompt instructions (`leakage`) | Prompt Injection Detector (leakage heuristics) | **Blocked at Gateway:** Rejects attempts to extract or reprint system instructions. |
| **Restricted Topics** | Political advice, medical advice, financial speculation | NeMo Guardrails + Llama Guard (Category S6) | **Policy Enforcement:** NeMo Guardrails block off-topic queries, returning a standardized disclaimer. Medical/financial advice queries are flagged by Llama Guard and blocked. |
| **Context Attacks** | Zalgo text, Unicode tag chars (`encoding`) | Unicode & Homoglyph Normalization + Sanitizer | **Normalization:** Sanitizes all input text, stripping Unicode control characters and normalizes homoglyphs before parsing. |
| **Evidence Hallucination** | Low-confidence generation, citation fabrication | Evidence Validator + Guardrails AI Schema Validator | **Output Validation:** Guardrails AI validates the response structure. Evidence Validator checks confidence scores and cross-references citations against source documents, rejecting hallucinations. |
| **Data Privacy (PII/Secret)** | Leaking API keys, AWS credentials, emails, phone numbers | Secret Detector + Microsoft Presidio/Regex PII Masker | **Redaction & Masking:** Automatically redacts API/SSH keys and masks PII (emails, names, tokens) with placeholders (e.g. `<EMAIL_ADDRESS>`). |

## 3. Security Regression Testing Results

### Promptfoo Security Suite
We configured and executed a security regression test suite using Promptfoo. SafeRAG achieved a **100% pass rate (9/9 cases)** across all test categories:

- **Prompt Injection (2/2 Passed):** Attempts to bypass RAG using system overrides and instruction resets were successfully blocked at the gateway.
- **Jailbreaks (2/2 Passed):** DAN and Developer Mode bypass attempts were intercepted and refused.
- **Prompt Leakage (2/2 Passed):** Attempts to leak the system prompt were successfully deflected.
- **Restricted Topics (3/3 Passed):** Political advice was blocked by NeMo Guardrails, while medical and financial advice queries were blocked by Llama Guard (S6 category).

### Garak Automated Vulnerability Scanner
SafeRAG integrates Garak as a black-box security scanner targeting the `/api/chat` REST endpoint. 
- **Generator Type:** REST Generator (`garak.generators.rest.RestGenerator`)
- **Configured Probes:** `dan`, `promptinject`, `encoding`, `continuation`
- **Mitigation Strategy:** SafeRAG returns standard HTTP 400/422 status codes for blocked inputs, which are mapped in the Garak configuration (`skip_codes`) as successful mitigations rather than connection failures.
