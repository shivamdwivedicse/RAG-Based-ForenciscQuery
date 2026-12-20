"""Compare retrieval scores for case questions and clearly off-topic questions."""

import re
from pathlib import Path

from rag import load_index, retrieve


OFF_TOPIC_QUESTIONS = [
    "What is the capital of France?",
    "Who won the IPL in 2020?",
    "How do I make pasta?",
    "What is the weather in Delhi today?",
]


def read_question_groups(path: str = "tests/questions.md") -> list[tuple[str, str]]:
    """Read answerable and unanswerable questions with their expected types."""
    content = Path(path).read_text(encoding="utf-8-sig")
    groups = []
    for heading, question_type in (
        ("## Answerable", "answerable"),
        ("## Unanswerable from these documents", "unanswerable"),
    ):
        if heading not in content:
            raise ValueError(f"Missing question section in {path}: {heading}")
        section = content.split(heading, maxsplit=1)[1]
        section = section.split("\n## ", maxsplit=1)[0]
        groups.extend(
            (question, question_type)
            for question in re.findall(r"(?m)^\d+\.\s+\*\*(.+?)\*\*", section)
        )
    if not groups:
        raise ValueError(f"No questions found in {path}")
    return groups


def main() -> None:
    """Run retrieval only and summarize the score ranges."""
    index, chunks = load_index()
    questions = read_question_groups()
    questions.extend((question, "off-topic") for question in OFF_TOPIC_QUESTIONS)

    scored_questions = []
    for question, question_type in questions:
        results = retrieve(question, index, chunks, top_k=5)
        top_score = results[0]["score"] if results else 0.0
        scored_questions.append((question, question_type, top_score))

    print(f"{'Question':<90} | {'Type':<13} | Top score")
    print("-" * 119)
    for question, question_type, score in scored_questions:
        print(f"{question:<90} | {question_type:<13} | {score:.4f}")

    answerable_scores = [
        score
        for _, question_type, score in scored_questions
        if question_type == "answerable"
    ]
    off_topic_scores = [
        score
        for _, question_type, score in scored_questions
        if question_type == "off-topic"
    ]
    min_answerable = min(answerable_scores)
    max_off_topic = max(off_topic_scores)
    suggested_threshold = (min_answerable + max_off_topic) / 2

    print(f"\nMinimum answerable score: {min_answerable:.4f}")
    print(f"Maximum off-topic score: {max_off_topic:.4f}")
    print(f"Suggested threshold: {suggested_threshold:.4f}")
    if max_off_topic >= min_answerable:
        print("Note: answerable and off-topic scores overlap; tune with this in mind.")


if __name__ == "__main__":
    main()
