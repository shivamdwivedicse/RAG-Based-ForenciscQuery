"""FastAPI endpoints for the ForensicQuery evidence demo."""

import asyncio
import shutil
import uuid
from collections import Counter
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool

from qa import CACHE_FILE, answer_question
from rag import build_index, load_documents, load_index


PROJECT_DIR = Path(__file__).resolve().parent
STATIC_DIR = PROJECT_DIR / "static"
UPLOADS_DIR = PROJECT_DIR / "uploads"
MAX_UPLOADS = 10
MAX_FILE_BYTES = 1024 * 1024


class AskRequest(BaseModel):
    """Request body for an evidence question."""

    question: str
    use_cache: bool = True


def _summarize_files(
    chunks: list[dict[str, Any]],
    file_names: list[str] | None = None,
) -> list[dict[str, Any]]:
    """Build file metadata from the uploaded names and resulting chunks."""
    chunk_counts = Counter(chunk["source_file"] for chunk in chunks)
    names = sorted(file_names if file_names is not None else chunk_counts)
    return [
        {
            "name": name,
            "type": Path(name).suffix.lstrip(".").lower(),
            "chunks": chunk_counts[name],
        }
        for name in names
    ]


def _clear_answer_cache() -> None:
    """Remove cached answers before changing to a different document set."""
    if CACHE_FILE.exists():
        CACHE_FILE.unlink()


def _safe_filename(filename: str | None) -> str:
    """Keep only a safe basename from a client-supplied upload name."""
    if not filename:
        raise HTTPException(status_code=400, detail="Each upload needs a filename.")
    safe_name = Path(filename.replace("\\", "/")).name.strip()
    if safe_name in {"", ".", ".."}:
        raise HTTPException(status_code=400, detail="Each upload needs a valid filename.")
    return safe_name


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Load the vector index once when the application starts."""
    index, chunks = load_index()
    app.state.demo_index = index
    app.state.demo_chunks = chunks
    app.state.active_index = index
    app.state.active_chunks = chunks
    app.state.active_files = _summarize_files(chunks)
    app.state.mode = "demo"
    app.state.index_lock = asyncio.Lock()
    yield


app = FastAPI(title="ForensicQuery API", lifespan=lifespan)


@app.get("/api/info")
async def get_info() -> dict[str, Any]:
    """Return case metadata and the files represented in the loaded index."""
    return {
        "case_id": "FQ-2026-017",
        "files": app.state.active_files,
        "total_chunks": len(app.state.active_chunks),
        "mode": app.state.mode,
    }


@app.post("/api/ask")
async def ask(request: AskRequest) -> dict[str, Any]:
    """Run retrieval and answer generation off the async event loop."""
    question = request.question.strip()
    if not question:
        raise HTTPException(status_code=400, detail="Question cannot be empty.")
    if len(question) > 500:
        raise HTTPException(
            status_code=400,
            detail="Question must be 500 characters or fewer.",
        )

    async with app.state.index_lock:
        return await run_in_threadpool(
            answer_question,
            question,
            app.state.active_index,
            app.state.active_chunks,
            request.use_cache,
        )


@app.post("/api/upload")
async def upload_documents(files: list[UploadFile] = File(...)) -> dict[str, Any]:
    """Index a new batch of TXT/CSV files and activate it for subsequent questions."""
    if not files:
        raise HTTPException(status_code=400, detail="Select at least one file to upload.")
    if len(files) > MAX_UPLOADS:
        raise HTTPException(
            status_code=400,
            detail=f"You can upload at most {MAX_UPLOADS} files at a time.",
        )

    prepared_files = []
    seen_names = set()
    for upload in files:
        name = _safe_filename(upload.filename)
        if Path(name).suffix.lower() not in {".txt", ".csv"}:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported file type for {name}. Upload .txt or .csv files only.",
            )
        if name.casefold() in seen_names:
            raise HTTPException(
                status_code=400,
                detail=f"Duplicate filename in this upload: {name}",
            )
        seen_names.add(name.casefold())

        contents = await upload.read(MAX_FILE_BYTES + 1)
        if len(contents) > MAX_FILE_BYTES:
            raise HTTPException(
                status_code=400,
                detail=f"{name} exceeds the 1 MB per-file limit.",
            )
        prepared_files.append((name, contents))

    batch_dir = UPLOADS_DIR / uuid.uuid4().hex
    batch_dir.mkdir(parents=True, exist_ok=False)
    for name, contents in prepared_files:
        (batch_dir / name).write_bytes(contents)

    try:
        chunks = await run_in_threadpool(load_documents, str(batch_dir))
    except (UnicodeDecodeError, ValueError) as error:
        shutil.rmtree(batch_dir)
        raise HTTPException(
            status_code=400,
            detail=f"Could not read uploaded documents: {error}",
        ) from error

    if not chunks:
        shutil.rmtree(batch_dir)
        raise HTTPException(
            status_code=400,
            detail="The selected files contain no indexable text or CSV rows.",
        )

    index = await run_in_threadpool(build_index, chunks)
    names = [name for name, _ in prepared_files]
    file_summaries = _summarize_files(chunks, names)

    async with app.state.index_lock:
        _clear_answer_cache()
        app.state.active_index = index
        app.state.active_chunks = chunks
        app.state.active_files = file_summaries
        app.state.mode = "custom"

    return {"files": file_summaries, "total_chunks": len(chunks)}


@app.post("/api/reset")
async def reset_to_demo() -> dict[str, Any]:
    """Restore the default demo index and clear any answers from custom files."""
    async with app.state.index_lock:
        _clear_answer_cache()
        app.state.active_index = app.state.demo_index
        app.state.active_chunks = app.state.demo_chunks
        app.state.active_files = _summarize_files(app.state.demo_chunks)
        app.state.mode = "demo"
    return {
        "files": app.state.active_files,
        "total_chunks": len(app.state.active_chunks),
        "mode": app.state.mode,
    }


@app.get("/api/examples")
async def get_examples() -> dict[str, list[str]]:
    """Return sample questions that exercise answers, conflicts, and abstention."""
    return {
        "examples": [
            "What are the three missing prototype inventory IDs?",
            "What happened on camera CAM-SVC-03 at 10:52 PM?",
            "What was notable about the 11:04 PM login for rahul_k?",
            "What time did Sunita Devi see the crossing, and how does it differ from Ramesh Yadav's account?",
            "What was the getaway vehicle's registration number?",
            "What are the retail serial numbers of the missing laptops?",
        ]
    }


app.mount("/", StaticFiles(directory=str(STATIC_DIR), html=True), name="static")
