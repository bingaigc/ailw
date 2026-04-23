"""
backend/app.py
--------------
FastAPI application for the AI-detection & rewriting system.

New routes added in this version:
  POST /rewrite_heavy   – Rewrite a single heavy sentence
  POST /export_pdf      – Generate a PDF report and stream it for download
  POST /batch_process   – Process multiple .docx files, return JSON results

Run with:
    uvicorn app:app --reload
"""

import io
import re
from typing import List

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel

app = FastAPI(
    title="AI 去味降重系统 API",
    version="2.0.0",
    description="Sentence-level AI-detection, rewriting, PDF export, and batch processing.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Pydantic models ────────────────────────────────────────────────────────────

class Sentence(BaseModel):
    id: int
    text: str
    level: str = "safe"
    rewritten: str | None = None
    similarity: float | None = None


class ExportRequest(BaseModel):
    sentences: List[Sentence]


class RewriteRequest(BaseModel):
    id: int
    text: str


# ── Internal helpers ───────────────────────────────────────────────────────────

def _split_sentences(text: str) -> List[str]:
    """Split a paragraph into individual sentences on CJK / Latin punctuation."""
    parts = re.split(r"[。！？!?.]+", text)
    return [p.strip() for p in parts if p.strip()]


def _read_docx_sentences(file_bytes: bytes) -> List[str]:
    """Extract all non-empty sentences from the paragraphs of a .docx file."""
    import docx  # python-docx

    doc = docx.Document(io.BytesIO(file_bytes))
    sentences: List[str] = []
    for para in doc.paragraphs:
        stripped = para.text.strip()
        if stripped:
            sentences.extend(_split_sentences(stripped))
    return sentences


def _classify_sentence(text: str) -> dict:
    """
    Placeholder classifier – replace with real AI-detection logic.
    Returns a dict with keys 'level' and 'similarity'.
    """
    import hashlib

    # Deterministic pseudo-random score based on text content (reproducible)
    digest = int(hashlib.sha256(text.encode()).hexdigest(), 16)
    similarity = round((digest % 1000) / 1000.0, 2)

    if similarity > 0.75:
        level = "heavy"
    elif similarity > 0.40:
        level = "medium"
    else:
        level = "safe"

    return {"level": level, "similarity": similarity}


def _rewrite_sentence(text: str) -> str:
    """
    Placeholder rewriter – replace with a real LLM / paraphrase model call
    before deploying to production.  Currently echoes the input back unchanged.
    """
    return text


# ── Routes ─────────────────────────────────────────────────────────────────────

@app.post("/rewrite_heavy", summary="改写单个重度句子")
async def rewrite_heavy(req: RewriteRequest):
    """
    Rewrite a heavy sentence to reduce its AI-generated characteristics.
    Returns the rewritten text and the new (post-rewrite) level.
    """
    rewritten = _rewrite_sentence(req.text)
    # After a successful rewrite we assume the sentence is now safe.
    # A real implementation would re-classify the rewritten text.
    return {"id": req.id, "rewritten": rewritten, "level": "safe"}


@app.post("/export_pdf", summary="生成并下载 PDF 检测报告")
async def export_pdf(req: ExportRequest):
    """
    Receive sentence data, generate a professional PDF report via
    backend/report.py, and stream it as an attachment.
    """
    try:
        from report import generate_report
    except ImportError:
        try:
            from backend.report import generate_report
        except ImportError as exc:
            raise HTTPException(
                status_code=500,
                detail="PDF 报告模块不可用，请联系管理员。",
            ) from exc

    sentences_data = [s.model_dump() for s in req.sentences]

    try:
        pdf_bytes = generate_report(sentences_data)
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="PDF 生成失败，请稍后重试。",
        ) from exc

    return StreamingResponse(
        io.BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="report.pdf"'},
    )


@app.post("/batch_process", summary="批量处理多个 .docx 文件")
async def batch_process(files: List[UploadFile] = File(...)):
    """
    Accept multiple .docx uploads, run the detection pipeline on each one,
    and return a JSON object containing per-file statistics and sentence data.
    """
    results = []

    for upload in files:
        content = await upload.read()

        try:
            sentences_text = _read_docx_sentences(content)
        except Exception:
            results.append(
                {
                    "filename": upload.filename,
                    "error": "文件解析失败，请确认上传的是有效的 .docx 文件。",
                }
            )
            continue

        analyzed: List[dict] = []
        for idx, text in enumerate(sentences_text):
            info = _classify_sentence(text)
            analyzed.append(
                {
                    "id": idx,
                    "text": text,
                    "level": info["level"],
                    "similarity": info["similarity"],
                    "rewritten": None,
                }
            )

        total = len(analyzed)
        heavy = sum(1 for s in analyzed if s["level"] == "heavy")
        medium = sum(1 for s in analyzed if s["level"] == "medium")
        safe = sum(1 for s in analyzed if s["level"] == "safe")
        score = max(0, 100 - heavy * 5 - medium * 2)

        results.append(
            {
                "filename": upload.filename,
                "total": total,
                "heavy": heavy,
                "medium": medium,
                "safe": safe,
                "score": score,
                "sentences": analyzed,
            }
        )

    return JSONResponse(content={"results": results})
