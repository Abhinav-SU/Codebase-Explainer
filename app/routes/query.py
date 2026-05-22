"""
Query endpoint with graceful degradation when AI is unavailable.
"""
import json
import time
from typing import List, Optional, Dict, Any
from datetime import datetime

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field

from app.config import settings
from utils.logger import setup_logger

router = APIRouter()
logger = setup_logger(__name__)


class QueryRequest(BaseModel):
    """Query request model."""
    question: str = Field(..., min_length=5, max_length=500)
    search_mode: str = "hybrid"
    max_results: int = Field(default=5, ge=1, le=20)


class QuerySource(BaseModel):
    """Source document for query result."""
    filepath: str
    relevance_score: float
    text_snippet: str
    match_type: str


class QueryResponse(BaseModel):
    """Query response model."""
    upload_id: str
    question: str
    answer: str
    confidence: float
    sources: List[QuerySource]
    timestamp: str
    mode: str


class SummaryRetrievalService:
    """Retrieve relevant summary snippets from persisted summary files."""

    def __init__(self):
        self.summaries_dir = settings.get_absolute_path(settings.summaries_dir)

    def _load_summary_data(self, upload_id: str) -> Dict[str, Any]:
        summary_file = self.summaries_dir / upload_id / "file_summaries.json"
        if not summary_file.exists():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"Summaries not found for upload {upload_id}. "
                    f"Generate them first with POST /summary/{upload_id}."
                ),
            )

        try:
            with open(summary_file, "r", encoding="utf-8") as fh:
                return json.load(fh)
        except json.JSONDecodeError as exc:
            logger.error(f"Invalid summary JSON for {upload_id}: {exc}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Stored summaries are corrupted and cannot be read.",
            )

    def find_relevant_sources(self, upload_id: str, question: str, max_results: int) -> List[QuerySource]:
        data = self._load_summary_data(upload_id)
        files = data.get("files", [])
        keywords = {token.lower() for token in question.split() if len(token) > 2}

        ranked_sources: List[QuerySource] = []
        for file_summary in files:
            template = file_summary.get("template_summary", {})
            imports = template.get("imports", [])
            classes = [item.get("name", "") for item in template.get("classes", [])]
            functions = [item.get("name", "") for item in template.get("functions", [])]
            blob = " ".join(imports + classes + functions).lower()

            overlap = sum(1 for keyword in keywords if keyword in blob)
            if overlap == 0 and keywords:
                continue

            relevance = overlap / max(len(keywords), 1)
            summary_bits = []
            if classes:
                summary_bits.append(f"Classes: {', '.join(classes[:3])}")
            if functions:
                summary_bits.append(f"Functions: {', '.join(functions[:4])}")
            if imports:
                summary_bits.append(f"Imports: {', '.join(imports[:3])}")
            if not summary_bits:
                summary_bits.append("No extracted symbols available.")

            ranked_sources.append(
                QuerySource(
                    filepath=file_summary.get("filepath", "unknown"),
                    relevance_score=round(relevance, 3),
                    text_snippet=" | ".join(summary_bits),
                    match_type="keyword_overlap" if overlap else "fallback",
                )
            )

        if not ranked_sources:
            for file_summary in files[:max_results]:
                ranked_sources.append(
                    QuerySource(
                        filepath=file_summary.get("filepath", "unknown"),
                        relevance_score=0.1,
                        text_snippet="Fallback context from generated summaries.",
                        match_type="fallback",
                    )
                )

        ranked_sources.sort(key=lambda source: source.relevance_score, reverse=True)
        return ranked_sources[:max_results]

    def build_template_answer(self, question: str, sources: List[QuerySource]) -> str:
        source_lines = [f"- {source.filepath}: {source.text_snippet}" for source in sources[:5]]
        return (
            f"Answer based on generated code summaries for: '{question}'.\n\n"
            "Most relevant files:\n"
            + "\n".join(source_lines)
            + "\n\nGenerate AI mode summaries and configure GEMINI_API_KEY for richer semantic answers."
        )

    def build_ai_prompt(self, question: str, sources: List[QuerySource]) -> str:
        context = "\n".join(
            f"{idx + 1}. File: {source.filepath}\n   Evidence: {source.text_snippet}"
            for idx, source in enumerate(sources[:8])
        )
        return (
            "You are answering questions about a source codebase.\n"
            "Use only the provided context snippets.\n"
            "If confidence is low, say what is missing.\n\n"
            f"Question: {question}\n\n"
            f"Context:\n{context}\n\n"
            "Answer in 3-6 concise sentences."
        )

    def ask_gemini_with_retry(self, prompt: str, retries: int = 3, base_delay_seconds: float = 0.8) -> str:
        import google.generativeai as genai

        genai.configure(api_key=settings.gemini_api_key)
        model = genai.GenerativeModel("gemini-2.0-flash")

        last_error: Optional[Exception] = None
        for attempt in range(retries):
            try:
                response = model.generate_content(
                    prompt,
                    generation_config={"temperature": 0.2, "max_output_tokens": 500},
                )
                answer = getattr(response, "text", None)
                if answer:
                    return answer.strip()
                raise ValueError("Empty response from Gemini")
            except Exception as exc:
                last_error = exc
                if attempt < retries - 1:
                    sleep_for = base_delay_seconds * (2 ** attempt)
                    time.sleep(sleep_for)
                else:
                    break

        raise RuntimeError(f"Gemini request failed after retries: {last_error}")


retrieval_service = SummaryRetrievalService()


@router.post("/{upload_id}", response_model=QueryResponse)
async def query_codebase(upload_id: str, request: QueryRequest):
    """
    Ask questions about the codebase.
    
    **Note**: This endpoint requires Google Gemini API key to be configured.
    If AI is not available, returns a helpful error message.
    """
    logger.info(f"Query for {upload_id}: {request.question}")
    
    # Check if upload exists
    upload_dir = settings.get_absolute_path(settings.upload_dir) / upload_id
    if not upload_dir.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Upload {upload_id} not found"
        )
    
    sources = retrieval_service.find_relevant_sources(
        upload_id=upload_id,
        question=request.question,
        max_results=request.max_results,
    )

    if settings.ai_available:
        prompt = retrieval_service.build_ai_prompt(request.question, sources)
        try:
            answer = retrieval_service.ask_gemini_with_retry(prompt)
            confidence = min(0.95, max(0.3, (sources[0].relevance_score if sources else 0.2) + 0.25))
            mode = "ai_retrieval"
        except Exception as exc:
            logger.warning(f"AI query failed, returning template fallback: {exc}")
            answer = retrieval_service.build_template_answer(request.question, sources)
            confidence = min(0.75, max(0.2, sources[0].relevance_score if sources else 0.2))
            mode = "template_fallback"
    else:
        answer = retrieval_service.build_template_answer(request.question, sources)
        confidence = min(0.75, max(0.2, sources[0].relevance_score if sources else 0.2))
        mode = "template_only"

    return QueryResponse(
        upload_id=upload_id,
        question=request.question,
        answer=answer,
        confidence=round(confidence, 3),
        sources=sources,
        timestamp=datetime.utcnow().isoformat(),
        mode=mode
    )
