"""Grounded question answering using retrieved case-file evidence and Gemini."""

import json
import os
import re
import time
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from google import genai
from google.genai import types

from rag import retrieve


load_dotenv()

SIMILARITY_THRESHOLD = 0.25
TOP_K = 5
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
CACHE_FILE = Path("cache/answers.json")
RETRY_DELAYS = (2, 4, 8)

INSUFFICIENT_ANSWER = (
    "Insufficient evidence: the case documents do not contain information "
    "to answer this question."
)

SYSTEM_PROMPT = (
    "You are ForensicQuery, an assistant that answers ONLY from the provided "
    "evidence excerpts of a FICTIONAL case. Use only the excerpts; never use "
    "outside knowledge or guess. Cite every factual claim with source labels "
    "such as [S1] and [S2]. If witnesses conflict, show both versions with "
    "their citations and say they conflict. Do not accuse anyone; retrieved "
    "excerpts are not proof of wrongdoing. Keep the answer short and clear. "
    "If the excerpts lack the answer, set sufficient to false. Reply with "
    "ONLY a JSON object in this format: "
    '{"sufficient": true, "answer": "short answer with [S#] citations", '
    '"used_sources": ["S1", "S3"]}. The sufficient value must be a JSON '
    "boolean, and used_sources must contain only source labels used in the answer."
)


def _format_sources(results: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Add stable citation labels and initially mark every source uncited."""
    return [
        {
            "label": f"S{number}",
            "source_file": result["source_file"],
            "line_start": result["line_start"],
            "line_end": result["line_end"],
            "score": float(result["score"]),
            "text": result["text"],
            "cited": False,
        }
        for number, result in enumerate(results, start=1)
    ]


def _make_result(
    query: str,
    answer: str,
    abstained: bool,
    top_score: float,
    sources: list[dict[str, Any]],
) -> dict[str, Any]:
    """Build the common response shape returned by answer_question."""
    return {
        "question": query,
        "answer": answer,
        "abstained": abstained,
        "top_score": top_score,
        "sources": sources,
        "confidence": "None" if abstained else "Low",
    }


def _parse_response(text: str) -> dict[str, Any]:
    """Parse JSON, retrying once after removing optional Markdown fences."""
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        cleaned = re.sub(r"\A```(?:json)?\s*|\s*```\Z", "", text.strip(), flags=re.I)
        return json.loads(cleaned)


def _is_retryable(error: Exception) -> bool:
    """Return whether a Gemini API error represents a temporary 429 or 503."""
    status = getattr(error, "code", None)
    if status is None:
        status = getattr(error, "status_code", None)
    if status in (429, 503):
        return True

    message = str(error).upper()
    return "429" in message or "503" in message or "RESOURCE_EXHAUSTED" in message


def _generate_response(prompt: str) -> str:
    """Call Gemini, retrying 429 and 503 responses with exponential backoff."""
    client = genai.Client(
        api_key=GEMINI_API_KEY,
        http_options=types.HttpOptions(api_version="v1beta"),
    )

    for attempt in range(len(RETRY_DELAYS) + 1):
        try:
            response = client.models.generate_content(
                model=GEMINI_MODEL,
                contents=prompt,
                config=types.GenerateContentConfig(
                    temperature=0,
                    response_mime_type="application/json",
                ),
            )
            text = (response.text or "").strip()
            if not text:
                raise ValueError("Gemini returned an empty response.")
            return text
        except Exception as error:
            if not _is_retryable(error) or attempt == len(RETRY_DELAYS):
                raise
            time.sleep(RETRY_DELAYS[attempt])

    raise RuntimeError("Gemini response retries were exhausted.")


def _read_cache(path: Path) -> dict[str, Any]:
    """Read cached answers, returning an empty mapping when no cache exists."""
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as file:
        cache = json.load(file)
    if not isinstance(cache, dict):
        raise ValueError(f"Answer cache must contain a JSON object: {path}")
    return cache


def _write_cache(path: Path, cache: dict[str, Any]) -> None:
    """Create the cache directory and save completed answers as JSON."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as file:
        json.dump(cache, file, ensure_ascii=False, indent=2)


def answer_question(
    query: str,
    index: Any,
    chunks: list[dict[str, Any]],
    use_cache: bool = True,
) -> dict[str, Any]:
    """Retrieve evidence, answer from grounded excerpts, and abstain if needed."""
    cache_key = query.lower()
    cache = _read_cache(CACHE_FILE) if use_cache else {}
    if use_cache and cache_key in cache:
        cached_result = cache[cache_key]
        if isinstance(cached_result, dict):
            return cached_result
        raise ValueError(f"Cached answer is not a JSON object: {cache_key}")

    results = retrieve(query, index, chunks, top_k=TOP_K)
    sources = _format_sources(results)
    top_score = sources[0]["score"] if sources else 0.0
    response = _make_result(
        query,
        INSUFFICIENT_ANSWER,
        True,
        top_score,
        sources,
    )

    if top_score < SIMILARITY_THRESHOLD:
        if use_cache:
            cache[cache_key] = response
            _write_cache(CACHE_FILE, cache)
        return response

    if not GEMINI_API_KEY:
        message = "Unable to call Gemini: GEMINI_API_KEY is not configured."
        response.update({"answer": message, "abstained": False, "error": message})
        return response

    evidence = "\n\n".join(
        f"[{source['label']}] File: {source['source_file']}, "
        f"lines {source['line_start']}-{source['line_end']}\n"
        f"{source['text']}"
        for source in sources
    )
    prompt = f"{SYSTEM_PROMPT}\n\nEvidence excerpts:\n{evidence}\n\nQuestion: {query}"

    try:
        response_text = _generate_response(prompt)
    except Exception as error:
        print(f"Gemini API error: {error}")
        message = f"Unable to generate an answer with Gemini: {error}"
        response.update({"answer": message, "abstained": False, "error": message})
        return response

    try:
        payload = _parse_response(response_text)
    except (json.JSONDecodeError, TypeError) as error:
        message = f"Gemini returned invalid JSON: {error}"
        response.update({"answer": message, "abstained": False, "error": message})
        return response

    answer = payload.get("answer", "") if isinstance(payload, dict) else ""
    raw_used_sources = payload.get("used_sources", []) if isinstance(payload, dict) else []
    if not isinstance(answer, str):
        answer = ""
    if not isinstance(raw_used_sources, list):
        raw_used_sources = []

    available_labels = {source["label"] for source in sources}
    used_labels = {
        label
        for label in raw_used_sources
        if isinstance(label, str) and label in available_labels
    }
    answer_labels = set(re.findall(r"\[(S\d+)\]", answer))
    valid_citations = used_labels & answer_labels

    # Remove citation markers that refer to excerpts not included in this prompt.
    answer = re.sub(
        r"\[(S\d+)\]",
        lambda match: match.group(0)
        if match.group(1) in available_labels
        else "",
        answer,
    ).strip()
    for source in sources:
        source["cited"] = source["label"] in valid_citations

    sufficient = isinstance(payload, dict) and payload.get("sufficient") is True
    grounded = bool(used_labels and valid_citations and answer)
    if not sufficient or not grounded:
        response["sources"] = sources
        if use_cache:
            cache[cache_key] = response
            _write_cache(CACHE_FILE, cache)
        return response

    cited_count = sum(source["cited"] for source in sources)
    confidence = (
        "High"
        if top_score >= 0.55 and cited_count >= 2
        else "Medium"
        if cited_count >= 1
        else "Low"
    )
    response.update(
        {
            "answer": answer,
            "abstained": False,
            "sources": sources,
            "confidence": confidence,
        }
    )
    if use_cache:
        cache[cache_key] = response
        _write_cache(CACHE_FILE, cache)
    return response
