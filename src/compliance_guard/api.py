from __future__ import annotations

import io
import tempfile
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from .graph import check_document
from .rules import mask_pii

MAX_UPLOAD = 4 * 1024 * 1024

app = FastAPI(title="Agentic Document Compliance Guard")
app.add_middleware(CORSMiddleware, allow_origins=["https://yeginbatuhan.github.io"], allow_methods=["GET", "POST"],
                   allow_headers=["Content-Type"])


class CheckRequest(BaseModel):
    text: str = Field(min_length=20, max_length=20000)
    doc_id: str = ""


class DemoRequest(BaseModel):
    text: str = Field(min_length=40, max_length=8000)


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


def demo_view(state: dict) -> dict:
    audit = state["audit"]
    return {key: audit[key] for key in ("verdict", "missing", "special_data_terms", "retries", "llm_calls", "seconds",
                                        "requirements")} | {"sentences": len(state.get("sentences", [])),
                                                            "text": mask_pii(state.get("text", ""))}


@app.post("/check", response_model=CheckResponse)
def check(request: CheckRequest) -> CheckResponse:
    audit = check_document(request.text, doc_id=request.doc_id)["audit"]
    return CheckResponse(**{key: audit[key] for key in CheckResponse.model_fields})


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/health")
def api_health() -> dict:
    return {"ok": True}


@app.post("/api/check")
def api_check(body: DemoRequest) -> dict:
    return demo_view(check_document(body.text.strip(), doc_id="web-demo", source="web-demo"))


@app.post("/api/check-image")
async def api_check_image(file: UploadFile = File(...)) -> dict:
    from PIL import Image

    data = await file.read(MAX_UPLOAD + 1)
    if len(data) > MAX_UPLOAD:
        raise HTTPException(413, "En fazla 4 MB")
    try:
        image = Image.open(io.BytesIO(data))
        image.load()
    except Exception:
        raise HTTPException(415, "Görsel okunamadı")
    if image.width * image.height > 30_000_000:
        raise HTTPException(413, "Görsel çok büyük")
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "upload.png"
        image.convert("RGB").save(path)
        state = check_document(image_path=str(path), doc_id="web-demo-image", source="web-demo")
    return demo_view(state)
