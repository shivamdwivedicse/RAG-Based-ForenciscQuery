"""Run example questions against the saved local index."""

import re
from pathlib import Path
from typing import Any

import faiss

from rag import load_index, retrieve


def read_answerable_questions(path: str = "tests/questions.md") -> list[str]:
    """Extract the answerable questions from the demo question file."""
    content = Path(path).read_text(encoding="utf-8-sig")
    if "## Answerable" not in content:
        raise ValueError(f"No 'Answerable' section found in {path}")
    answerable_section = content.split("## Answerable", maxsplit=1)[1]
    answerable_section = answerable_section.split(
        "## Unanswerable", maxsplit=1
    )[0]
    questions = re.findall(r"(?m)^\d+\.\s+\*\*(.+?)\*\*", answerable_section)
    if not questions:
        raise ValueError(f"No questions found in the Answerable section of {path}")
    return questions


def print_results(
    question: str,
    index: faiss.Index,
    chunks: list[dict[str, Any]],
    top_k: int = 3,
) -> None:
    """Print retrieval matches and their source locations."""
    print(f"\nQuestion: {question}")
    for result in retrieve(question, index, chunks, top_k=top_k):
        print(
            f"  {result['source_file']} lines "
            f"{result['line_start']}-{result['line_end']} "
            f"(score: {result['score']:.4f})"
        )


def main() -> None:
    index, chunks = load_index()
    for question in read_answerable_questions():
        print_results(question, index, chunks)

    unanswerable_question = "What was the getaway vehicle's registration number?"
    print("\nUnanswerable question: top scores are shown for inspection only.")
    print_results(unanswerable_question, index, chunks)


if __name__ == "__main__":
    main()
