from __future__ import annotations

from fastapi import FastAPI
from pydantic import BaseModel, Field

from .graph import check_document

app = FastAPI(title="Agentic Document Compliance Guard")


class CheckRequest(BaseModel):
    text: str = Field(min_length=20, max_length=20000)
    doc_id: str = ""


class RequirementResult(BaseModel):
    present: bool
    attempts: int
    evidence: list[str]
    rejected: list[str]
    reason: str


class CheckResponse(BaseModel):
    verdict: str
    missing: list[str]
    special_data_terms: list[str]
    retries: int
    seconds: float
    requirements: dict[str, RequirementResult]


@app.post("/check", response_model=CheckResponse)
def check(request: CheckRequest) -> CheckResponse:
    audit = check_document(request.text, doc_id=request.doc_id)["audit"]
    return CheckResponse(**{key: audit[key] for key in CheckResponse.model_fields})


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}
