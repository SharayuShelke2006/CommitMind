import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, File, HTTPException, Query, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from backend.chat_parser import parse_whatsapp_chat
from backend.database import (
    get_commitment_by_id,
    get_commitment_history,
    get_people,
    get_recent_extracted_count,
    get_statistics,
    get_weekly_progress,
    init_db,
    list_commitments,
    delete_commitment,
    set_commitment_pinned,
    update_deadline,
    update_status
)
from backend.lifecycle import mark_overdue_commitments
from backend.pipeline import process_chat

MAX_UPLOAD_BYTES = 1_000_000
COMMITMENT_STATUSES = Literal[
    "pending",
    "completed",
    "overdue",
    "cancelled",
    "updated"
]


@asynccontextmanager
async def lifespan(_app):
    init_db()
    yield


app = FastAPI(
    title="CommitMind API",
    description=(
        "AI-assisted WhatsApp commitment extraction and persistent "
        "commitment lifecycle management."
    ),
    version="1.0.0",
    lifespan=lifespan
)

origins = [
    origin.strip()
    for origin in os.getenv(
        "COMMITMIND_CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173"
    ).split(",")
    if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Content-Type"]
)


class ChatRequest(BaseModel):
    chat_text: str = Field(min_length=1, max_length=1_000_000)
    use_ai: bool = False


class HealthResponse(BaseModel):
    status: str


class CommitmentResponse(BaseModel):
    id: int
    task: str
    person: str
    deadline: str | None = None
    status: COMMITMENT_STATUSES
    commitment_type: str | None = None
    evidence: str | None = None
    created_at: str
    confidence: float
    context_required: bool
    source: str
    model: str | None = None
    updated_at: str | None = None
    is_pinned: bool = False
    completed_at: str | None = None


class HistoryResponse(BaseModel):
    id: int
    commitment_id: int
    old_status: str | None = None
    new_status: str | None = None
    old_deadline: str | None = None
    new_deadline: str | None = None
    reason: str | None = None
    changed_at: str


class ProcessResponse(BaseModel):
    message_count: int
    use_ai: bool
    extracted_count: int
    commitments: list[CommitmentResponse]


class ExtractedCommitment(BaseModel):
    task: str
    person: str
    deadline: str | None
    status: Literal["pending"]
    commitment_type: Literal["definite", "tentative"]
    confidence: float
    evidence: str
    context_required: bool


class ExtractionMetadata(BaseModel):
    provider: str
    model: str


class ExtractionResponse(BaseModel):
    commitments: list[ExtractedCommitment]
    metadata: ExtractionMetadata = Field(alias="_metadata")


class StatisticsResponse(BaseModel):
    total: int
    pending: int
    completed: int
    overdue: int
    cancelled: int
    updated: int
    tentative: int


class WeeklyProgressDay(BaseModel):
    date: str
    pending: int
    completed: int


class AnalyticsResponse(BaseModel):
    recent_extracted_count: int
    weekly_progress: list[WeeklyProgressDay]


class StatusUpdate(BaseModel):
    status: COMMITMENT_STATUSES
    reason: str | None = Field(default=None, max_length=1000)


class DeadlineUpdate(BaseModel):
    deadline: str | None = Field(default=None, max_length=100)
    reason: str | None = Field(default=None, max_length=1000)


class PinnedUpdate(BaseModel):
    is_pinned: bool


class EvaluationRequest(BaseModel):
    with_llm: bool = False


@app.get("/api/health", response_model=HealthResponse)
def health_check():
    return {"status": "ok"}


@app.post("/api/process", response_model=ProcessResponse)
def process_chat_endpoint(request: ChatRequest):
    if len(request.chat_text.encode("utf-8")) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=413,
            detail="The submitted chat exceeds the 1 MB limit."
        )
    try:
        messages = parse_whatsapp_chat(request.chat_text)
        if not messages:
            raise HTTPException(
                status_code=422,
                detail="No WhatsApp messages were recognized."
            )
        result = process_chat(
            request.chat_text,
            use_ai=request.use_ai,
            return_details=True
        )
        return {
            "message_count": result["message_count"],
            "use_ai": request.use_ai,
            "extracted_count": result["extracted_count"],
            "commitments": list_commitments(limit=500)
        }
    except HTTPException:
        raise
    except (ValueError, RuntimeError) as error:
        raise HTTPException(status_code=502, detail=str(error)) from error


@app.post("/api/upload", response_model=ProcessResponse)
async def upload_chat(file: UploadFile = File(...), use_ai: bool = False):
    filename = file.filename or ""
    if Path(filename).suffix.lower() != ".txt":
        raise HTTPException(
            status_code=415,
            detail="Upload a WhatsApp .txt export."
        )

    try:
        content = await file.read(MAX_UPLOAD_BYTES + 1)
    finally:
        await file.close()
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=413,
            detail="The uploaded chat exceeds the 1 MB limit."
        )
    try:
        chat_text = content.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise HTTPException(
            status_code=400,
            detail="The uploaded chat must be UTF-8 encoded."
        ) from error

    request = ChatRequest(chat_text=chat_text, use_ai=use_ai)
    return await run_in_threadpool(process_chat_endpoint, request)


@app.post("/api/extract", response_model=ExtractionResponse)
def extract_chat_endpoint(request: ChatRequest):
    if len(request.chat_text.encode("utf-8")) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=413,
            detail="The submitted chat exceeds the 1 MB limit."
        )
    messages = parse_whatsapp_chat(request.chat_text)
    if not messages:
        raise HTTPException(
            status_code=422,
            detail="No WhatsApp messages were recognized."
        )
    try:
        from backend.extraction import extract_commitments

        return extract_commitments(messages)
    except (ValueError, RuntimeError) as error:
        raise HTTPException(status_code=502, detail=str(error)) from error


@app.get("/api/commitments", response_model=list[CommitmentResponse])
def get_commitments(
    search: str | None = Query(default=None, max_length=200),
    person: str | None = Query(default=None, max_length=200),
    status: COMMITMENT_STATUSES | None = None,
    deadline_type: Literal["with", "without"] | None = None,
    is_pinned: bool | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0)
):
    try:
        return list_commitments(
            search=search,
            person=person,
            status=status,
            deadline_type=deadline_type,
            is_pinned=is_pinned,
            limit=limit,
            offset=offset
        )
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@app.get("/api/commitments/search", response_model=list[CommitmentResponse])
def search_commitments(
    q: str = Query(min_length=1, max_length=200),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0)
):
    return list_commitments(search=q, limit=limit, offset=offset)


@app.get("/api/people", response_model=list[str])
def people():
    return get_people()


@app.get(
    "/api/commitments/pinned",
    response_model=list[CommitmentResponse]
)
def pinned_commitments():
    return list_commitments(is_pinned=True, limit=500)


@app.get(
    "/api/commitments/completed",
    response_model=list[CommitmentResponse]
)
def completed_commitments():
    return list_commitments(status="completed", limit=500)


@app.get("/api/commitments/{commitment_id}", response_model=CommitmentResponse)
def get_commitment(commitment_id: int):
    commitment = get_commitment_by_id(commitment_id)
    if commitment is None:
        raise HTTPException(status_code=404, detail="Commitment not found.")
    return commitment


@app.patch(
    "/api/commitments/{commitment_id}/status",
    response_model=CommitmentResponse
)
def patch_commitment_status(commitment_id: int, request: StatusUpdate):
    try:
        update_status(
            commitment_id,
            request.status,
            reason=request.reason
        )
    except ValueError as error:
        status_code = 404 if "not found" in str(error) else 422
        raise HTTPException(status_code=status_code, detail=str(error)) from error
    return get_commitment_by_id(commitment_id)


@app.patch(
    "/api/commitments/{commitment_id}/pin",
    response_model=CommitmentResponse
)
def patch_commitment_pin(commitment_id: int, request: PinnedUpdate):
    try:
        return set_commitment_pinned(commitment_id, request.is_pinned)
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


@app.delete(
    "/api/commitments/{commitment_id}",
    status_code=204
)
def remove_commitment(commitment_id: int):
    try:
        delete_commitment(commitment_id)
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    return Response(status_code=204)


@app.patch(
    "/api/commitments/{commitment_id}/deadline",
    response_model=CommitmentResponse
)
def patch_commitment_deadline(commitment_id: int, request: DeadlineUpdate):
    try:
        return update_deadline(
            commitment_id,
            request.deadline,
            reason=request.reason
        )
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


@app.get(
    "/api/commitments/{commitment_id}/history",
    response_model=list[HistoryResponse]
)
def commitment_history(commitment_id: int):
    if get_commitment_by_id(commitment_id) is None:
        raise HTTPException(status_code=404, detail="Commitment not found.")
    return get_commitment_history(commitment_id)


@app.get("/api/statistics", response_model=StatisticsResponse)
def dashboard_statistics():
    mark_overdue_commitments()
    return get_statistics()


@app.get("/api/analytics", response_model=AnalyticsResponse)
def dashboard_analytics():
    return {
        "recent_extracted_count": get_recent_extracted_count(),
        "weekly_progress": get_weekly_progress()
    }


@app.post("/api/evaluation")
def evaluation_endpoint(request: EvaluationRequest):
    try:
        from experiments.evaluate import run_evaluation

        return run_evaluation(with_llm=request.with_llm)
    except (ValueError, RuntimeError) as error:
        raise HTTPException(status_code=502, detail=str(error)) from error