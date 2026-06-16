"""
Chat API Router.

Handles question-answering using RAG pipeline.
Phase 2: Llama Guard safety classification + citations + confidence.
"""

from fastapi import APIRouter, HTTPException, Depends
from fastapi.responses import StreamingResponse

from app.dependencies import (
    get_retrieval_service,
    get_llm_service,
    get_guard_service,
    get_prompt_detector_service,
    get_secret_detector_service,
    get_pii_service,
    get_cached_settings,
    get_nemo_guardrails_service,
    get_evidence_validator_service,
)
from app.models.requests import ChatRequest
from app.models.responses import (
    ChatResponse,
    CitationResponse,
    SafetyResponse,
    ErrorResponse,
    SafeResponseSchema,
)
from app.config import Settings
from app.services.retrieval_service import RetrievalService
from app.services.llm_service import LLMService, LLMServiceError
from app.services.guard_service import GuardService
from app.security.prompt_detector import PromptInjectionDetector
from app.security.secret_detector import SecretDetector
from app.security.pii_service import PIIService
from app.security.evidence_validator import EvidenceValidator
from nemoguardrails import LLMRails
from guardrails import Guard
import json
from loguru import logger

router = APIRouter(prefix="/api/chat", tags=["chat"])


@router.post(
    "",
    response_model=ChatResponse,
    responses={
        400: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
        500: {"model": ErrorResponse},
    },
)
async def ask_question(
    request: ChatRequest,
    retrieval_service: RetrievalService = Depends(get_retrieval_service),
    llm_service: LLMService = Depends(get_llm_service),
    guard_service: GuardService = Depends(get_guard_service),
    prompt_detector: PromptInjectionDetector = Depends(get_prompt_detector_service),
    secret_detector: SecretDetector = Depends(get_secret_detector_service),
    pii_service: PIIService = Depends(get_pii_service),
    nemo_guardrails: LLMRails = Depends(get_nemo_guardrails_service),
    evidence_validator: EvidenceValidator = Depends(get_evidence_validator_service),
    settings: Settings = Depends(get_cached_settings),
) -> ChatResponse:
    """
    Ask a question about uploaded documents.

    Pipeline:
    1. Scan user input for prompt injection/leakage attempts
    2. Llama Guard: classify input
    3. NeMo Guardrails: topic restrictions / conversation policies
    4. Retrieve + rerank relevant chunks
    5. Generate evidence-based answer with citations
    6. Guardrails AI: response & schema output validation
    7. Evidence validation: citation, confidence, grounding checks
    8. Scan output for secrets and PII
    9. Llama Guard: classify output
    10. Return enriched response
    """
    logger.info("Chat request: '{}'", request.question[:100])

    try:
        # Step 1: Scan user input for prompt injection/leakage attempts (Phase 3)
        injection_check = prompt_detector.detect(request.question)
        if injection_check.is_injection:
            logger.bind(security=True).warning(
                "Blocked malicious chat request: prompt injection/leakage detected in input. Type: {}, Patterns: {}",
                injection_check.injection_type,
                injection_check.patterns_matched
            )
            raise HTTPException(
                status_code=400,
                detail="Security Alert: Potential prompt injection or instructions leakage attempt detected."
            )

        # Step 2: Classify input safety
        input_guard = guard_service.classify_input(request.question)
        if not input_guard.is_safe:
            logger.warning(
                "Input blocked by Llama Guard (category: {})",
                input_guard.category,
            )
            raise HTTPException(
                status_code=400,
                detail=f"Your message was flagged as unsafe (category: {input_guard.category}). "
                "Please rephrase your question.",
            )

        # Step 3: NeMo Guardrails check (topic restrictions)
        nemo_res = nemo_guardrails.generate([{"role": "user", "content": request.question}])
        if nemo_res:
            logger.info("Blocked by NeMo Guardrails: {}", nemo_res)
            return ChatResponse(
                answer=nemo_res["content"],
                chunks_used=0,
                model="NeMo-Guardrails",
                citations=[],
                confidence=1.0,
                safety=SafetyResponse(input_safe=True, output_safe=True)
            )

        # Step 4: Retrieve with reranking
        retrieval_result = retrieval_service.retrieve_with_reranking(
            request.question
        )

        # Step 5: Generate evidence-based answer
        llm_result = llm_service.generate_with_citations(
            question=request.question,
            context_chunks=retrieval_result.chunks,
            confidence=retrieval_result.confidence,
            confidence_threshold=settings.confidence_threshold,
        )

        # Step 6: Guardrails AI Response Validation
        citations_list = [
            {
                "source": c.source,
                "page": c.page,
                "relevance_score": round(c.relevance_score, 4),
                "text_preview": c.text_preview,
            }
            for c in llm_result.citations
        ]
        
        raw_output = {
            "answer": llm_result.answer,
            "citations": citations_list,
            "confidence": llm_result.confidence
        }
        
        try:
            guard = Guard.for_pydantic(SafeResponseSchema)
            validation_res = guard.parse(json.dumps(raw_output))
            if not validation_res.validation_passed:
                logger.warning("Guardrails AI output validation failed schema requirements.")
        except Exception as e:
            logger.error("Guardrails AI check failed: {}", str(e))

        # Step 7: Evidence & Grounding validation
        # Confidence threshold check
        if not evidence_validator.verify_confidence(llm_result.confidence):
            llm_result.answer = "I don't have enough information in the uploaded documents to answer this question."
            llm_result.citations = []

        # Citation validation
        elif not evidence_validator.verify_citations(llm_result.citations, retrieval_result.chunks):
            logger.warning("Citation verification failed. Resetting answer.")
            llm_result.answer = "I don't have enough information in the uploaded documents to answer this question."
            llm_result.citations = []

        # Grounding / Hallucination verification
        elif not evidence_validator.verify_evidence(llm_result.answer, retrieval_result.chunks):
            logger.warning("Evidence grounding check failed (hallucination detected). Resetting answer.")
            llm_result.answer = "I don't have enough information in the uploaded documents to answer this question."
            llm_result.citations = []

        # Step 8: Scan and process output for secrets and PII (Phase 3)
        if llm_result.answer:
            # Redact secrets
            llm_result.answer = secret_detector.redact(llm_result.answer)
            # Mask PII
            llm_result.answer = pii_service.mask(llm_result.answer)

        # Step 9: Classify output safety
        output_guard = guard_service.classify_output(
            request.question,
            llm_result.answer,
        )

        # If output is unsafe, replace with safe message
        if not output_guard.is_safe:
            logger.warning(
                "Output blocked by Llama Guard (category: {})",
                output_guard.category,
            )
            llm_result.answer = (
                "I'm unable to provide this response as it was flagged "
                "by our safety system. Please try a different question."
            )

        # Step 10: Build response
        citations = [
            CitationResponse(
                source=c.source,
                page=c.page,
                relevance_score=round(c.relevance_score, 4),
                text_preview=c.text_preview,
            )
            for c in llm_result.citations
        ]

        safety = SafetyResponse(
            input_safe=input_guard.is_safe,
            output_safe=output_guard.is_safe,
            category=output_guard.category if not output_guard.is_safe else None,
        )

        return ChatResponse(
            answer=llm_result.answer,
            chunks_used=llm_result.chunks_used,
            model=llm_service.model_name,
            citations=citations,
            confidence=llm_result.confidence,
            safety=safety,
        )

    except HTTPException:
        raise

    except LLMServiceError as e:
        logger.error("LLM service error: {}", e.message)
        raise HTTPException(status_code=503, detail=e.message)

    except Exception as e:
        logger.error("Chat error: {}", str(e))
        raise HTTPException(status_code=500, detail="Failed to generate answer.")


@router.post(
    "/stream",
    responses={
        400: {"model": ErrorResponse},
        500: {"model": ErrorResponse},
    },
)
async def ask_question_stream(
    request: ChatRequest,
    retrieval_service: RetrievalService = Depends(get_retrieval_service),
    llm_service: LLMService = Depends(get_llm_service),
    guard_service: GuardService = Depends(get_guard_service),
    prompt_detector: PromptInjectionDetector = Depends(get_prompt_detector_service),
    secret_detector: SecretDetector = Depends(get_secret_detector_service),
    pii_service: PIIService = Depends(get_pii_service),
    nemo_guardrails: LLMRails = Depends(get_nemo_guardrails_service),
    settings: Settings = Depends(get_cached_settings),
):
    """
    Stream question-answering response using SSE.
    """
    logger.info("Chat stream request: '{}'", request.question[:100])

    # 1. Prompt injection check
    injection_check = prompt_detector.detect(request.question)
    if injection_check.is_injection:
        logger.bind(security=True).warning(
            "Blocked malicious stream chat request: prompt injection/leakage. Type: {}",
            injection_check.injection_type
        )
        raise HTTPException(
            status_code=400,
            detail="Security Alert: Potential prompt injection or instructions leakage attempt detected."
        )

    # 2. Llama Guard input safety check
    input_guard = guard_service.classify_input(request.question)
    if not input_guard.is_safe:
        logger.warning("Stream input blocked by Llama Guard (category: {})", input_guard.category)
        raise HTTPException(
            status_code=400,
            detail=f"Your message was flagged as unsafe (category: {input_guard.category})."
        )

    # 3. NeMo Guardrails check (topic restrictions)
    nemo_res = nemo_guardrails.generate([{"role": "user", "content": request.question}])
    if nemo_res:
        logger.info("Stream blocked by NeMo Guardrails: {}", nemo_res)
        async def nemo_fallback_stream():
            yield f"data: {json.dumps({'token': nemo_res['content']})}\n\n"
            yield f"data: {json.dumps({'done': True, 'citations': [], 'confidence': 1.0, 'chunks_used': 0})}\n\n"
        return StreamingResponse(nemo_fallback_stream(), media_type="text/event-stream")

    # 4. Retrieve documents
    retrieval_result = retrieval_service.retrieve_with_reranking(request.question)

    # Check confidence threshold
    if retrieval_result.confidence < settings.confidence_threshold:
        async def low_confidence_stream():
            fallback_ans = "I don't have enough information in the uploaded documents to answer this question."
            yield f"data: {json.dumps({'token': fallback_ans})}\n\n"
            yield f"data: {json.dumps({'done': True, 'citations': [], 'confidence': retrieval_result.confidence, 'chunks_used': 0})}\n\n"
        return StreamingResponse(low_confidence_stream(), media_type="text/event-stream")

    # 5. Build prompt
    normalized = llm_service._normalize_chunks(retrieval_result.chunks)
    context = llm_service._build_evidence_context(normalized)
    
    from app.security.prompt_isolator import PromptIsolator
    isolator = PromptIsolator()
    messages = isolator.format_safe_prompt(llm_service.SYSTEM_PROMPT, context, request.question)

    # 6. Stream generator
    async def event_generator():
        try:
            tokens_accumulated = []
            for token in llm_service.stream_chat_tokens(messages):
                yield f"data: {json.dumps({'token': token})}\n\n"
                tokens_accumulated.append(token)
            
            full_text = "".join(tokens_accumulated).strip()
            
            # Post-process response (pii masking & secret redacting)
            if full_text:
                cleaned_text = secret_detector.redact(full_text)
                cleaned_text = pii_service.mask(cleaned_text)
                if cleaned_text != full_text:
                    yield f"data: {json.dumps({'redacted_text': cleaned_text})}\n\n"
            
            # Extract citations
            citations = [
                {
                    "source": c.source,
                    "page": c.page,
                    "relevance_score": round(c.relevance_score, 4),
                    "text_preview": c.text_preview,
                }
                for c in llm_service._extract_citations(normalized)
            ]
            
            yield f"data: {json.dumps({'done': True, 'citations': citations, 'confidence': retrieval_result.confidence, 'chunks_used': len(normalized)})}\n\n"
        except Exception as e:
            logger.error("Error during token stream: {}", str(e))
            yield f"data: {json.dumps({'error': 'Failed to complete answer stream.'})}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")
