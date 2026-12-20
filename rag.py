"""Document loading, embedding, indexing, persistence, and retrieval for the RAG demo."""

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

import faiss
import numpy as np
import pandas as pd
from sentence_transformers import SentenceTransformer


MODEL_NAME = "all-MiniLM-L6-v2"
CHUNK_WORDS = 135
MIN_CHUNK_WORDS = 120
MAX_CHUNK_WORDS = 150
OVERLAP_WORDS = 25


@lru_cache(maxsize=1)
def _get_model() -> SentenceTransformer:
    """Load and reuse the embedding model."""
    return SentenceTransformer(MODEL_NAME)


def _make_text_chunks(path: Path) -> list[dict[str, Any]]:
    """Split a text file near paragraph or line boundaries, retaining source lines."""
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    words = [
        (match.group(), line_number)
        for line_number, line in enumerate(lines, start=1)
        for match in re.finditer(r"\S+", line)
    ]
    chunks = []
    start = 0

    while start < len(words):
        target_end = min(start + CHUNK_WORDS, len(words))
        if target_end < len(words):
            lower = min(start + MIN_CHUNK_WORDS, len(words))
            upper = min(start + MAX_CHUNK_WORDS, len(words))
            line_boundaries = [
                position
                for position in range(lower, upper + 1)
                if position == len(words)
                or words[position - 1][1] != words[position][1]
            ]
            if line_boundaries:
                target_end = min(
                    line_boundaries,
                    key=lambda position: abs(position - (start + CHUNK_WORDS)),
                )

        selected_words = words[start:target_end]
        text_parts = []
        previous_line = None
        for word, line_number in selected_words:
            if previous_line is not None:
                text_parts.append("\n" if line_number != previous_line else " ")
            text_parts.append(word)
            previous_line = line_number

        chunks.append(
            {
                "source_file": path.name,
                "chunk_id": f"{path.name}:{len(chunks) + 1:04d}",
                "line_start": selected_words[0][1],
                "line_end": selected_words[-1][1],
                "text": "".join(text_parts),
            }
        )

        if target_end == len(words):
            break
        start = max(start + 1, target_end - OVERLAP_WORDS)

    return chunks


def _make_csv_chunks(path: Path) -> list[dict[str, Any]]:
    """Turn each CSV record into one readable text chunk."""
    frame = pd.read_csv(
        path,
        comment="#",
        dtype=str,
        keep_default_na=False,
        encoding="utf-8-sig",
    )
    chunks = []
    for row_number, (_, row) in enumerate(frame.iterrows(), start=1):
        text = ", ".join(f"{column}: {row[column]}" for column in frame.columns)
        chunks.append(
            {
                "source_file": path.name,
                "chunk_id": f"{path.name}:{row_number:04d}",
                "line_start": row_number,
                "line_end": row_number,
                "text": text,
            }
        )
    return chunks


def load_documents(data_dir: str = "data") -> list[dict[str, Any]]:
    """Read every TXT and CSV file under data_dir into metadata-bearing chunks."""
    root = Path(data_dir)
    if not root.is_dir():
        raise FileNotFoundError(f"Data directory does not exist: {root}")

    files = sorted(
        path
        for path in root.rglob("*")
        if path.is_file() and path.suffix.lower() in {".txt", ".csv"}
    )
    chunks = []
    for path in files:
        if path.suffix.lower() == ".txt":
            chunks.extend(_make_text_chunks(path))
        else:
            chunks.extend(_make_csv_chunks(path))
    return chunks


def build_index(chunks: list[dict[str, Any]]) -> faiss.IndexFlatIP:
    """Embed chunk text and build a FAISS inner-product index over normalized vectors."""
    if not chunks:
        raise ValueError("Cannot build an index without document chunks.")

    texts = [chunk["text"] for chunk in chunks]
    embeddings = _get_model().encode(
        texts,
        convert_to_numpy=True,
        normalize_embeddings=True,
        show_progress_bar=True,
    )
    embeddings = np.ascontiguousarray(embeddings, dtype=np.float32)
    index = faiss.IndexFlatIP(embeddings.shape[1])
    index.add(embeddings)
    return index


def save_index(
    index: faiss.Index,
    chunks: list[dict[str, Any]],
    path: str = "index/",
) -> None:
    """Save a FAISS index and its corresponding chunk metadata."""
    output_dir = Path(path)
    output_dir.mkdir(parents=True, exist_ok=True)
    faiss.write_index(index, str(output_dir / "faiss.index"))
    with (output_dir / "chunks.json").open("w", encoding="utf-8") as file:
        json.dump(chunks, file, ensure_ascii=False, indent=2)


def load_index(path: str = "index/") -> tuple[faiss.Index, list[dict[str, Any]]]:
    """Load a persisted FAISS index and its matching chunk metadata."""
    input_dir = Path(path)
    index = faiss.read_index(str(input_dir / "faiss.index"))
    with (input_dir / "chunks.json").open("r", encoding="utf-8") as file:
        chunks = json.load(file)
    if index.ntotal != len(chunks):
        raise ValueError(
            f"Index contains {index.ntotal} vectors but metadata has {len(chunks)} chunks."
        )
    return index, chunks


def retrieve(
    query: str,
    index: faiss.Index,
    chunks: list[dict[str, Any]],
    top_k: int = 5,
) -> list[dict[str, Any]]:
    """Return the most similar chunks with cosine-similarity scores."""
    if top_k <= 0 or index.ntotal == 0:
        return []
    if index.ntotal != len(chunks):
        raise ValueError(
            f"Index contains {index.ntotal} vectors but metadata has {len(chunks)} chunks."
        )

    query_embedding = _get_model().encode(
        [query],
        convert_to_numpy=True,
        normalize_embeddings=True,
        show_progress_bar=False,
    )
    query_embedding = np.ascontiguousarray(query_embedding, dtype=np.float32)
    scores, positions = index.search(query_embedding, min(top_k, index.ntotal))

    results = []
    for score, position in zip(scores[0], positions[0]):
        chunk = chunks[int(position)]
        results.append(
            {
                "text": chunk["text"],
                "source_file": chunk["source_file"],
                "line_start": chunk["line_start"],
                "line_end": chunk["line_end"],
                "score": float(score),
            }
        )
    return results
