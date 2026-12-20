"""Run the questions in tests/questions.md against the local index and Gemini."""

import re
import time
from pathlib import Path

from qa import answer_question
from rag import load_index


def read_questions(path: str = "tests/questions.md") -> list[tuple[str, str]]:
    """Read questions together with the expected answer/abstain outcome."""
    content = Path(path).read_text(encoding="utf-8-sig")
    questions = []
    for heading, expected in (
        ("## Answerable", "answer"),
        ("## Unanswerable from these documents", "abstain"),
    ):
        if heading not in content:
            raise ValueError(f"Missing question section in {path}: {heading}")
        section = content.split(heading, maxsplit=1)[1]
        section = section.split("\n## ", maxsplit=1)[0]
        questions.extend(
            (question, expected)
            for question in re.findall(r"(?m)^\d+\.\s+\*\*(.+?)\*\*", section)
        )
    if not questions:
        raise ValueError(f"No questions found in {path}")
    return questions


def main() -> None:
    index, chunks = load_index()
    results = []
    answered = 0
    abstained = 0
    errors = 0

    questions = read_questions()
    for number, (question, expected) in enumerate(questions):
        result = answer_question(question, index, chunks)
        print(f"\nQuestion: {result['question']}")
        print(f"Answer: {result['answer']}")
        print(f"Abstained: {result['abstained']}")
        print(f"Top score: {result['top_score']:.4f}")
        print(f"Confidence: {result['confidence']}")

        cited_sources = [source for source in result["sources"] if source["cited"]]
        if cited_sources:
            print("Cited sources:")
            for source in cited_sources:
                print(
                    f"  [{source['label']}] {source['source_file']} "
                    f"lines {source['line_start']}-{source['line_end']}"
                )
        else:
            print("Cited sources: none")

        if "error" in result:
            errors += 1
            got = "error"
        elif result["abstained"]:
            abstained += 1
            got = "abstained"
        else:
            answered += 1
            got = "answered"

        passed = (
            (expected == "answer" and got == "answered")
            or (expected == "abstain" and got == "abstained")
        )
        results.append((question, expected, got, passed))
        if number < len(questions) - 1:
            time.sleep(1)

    print("\nResults:")
    print(f"{'Question':<90} | {'Expected':<8} | {'Got':<9} | PASS/FAIL")
    print("-" * 123)
    passed_count = 0
    for question, expected, got, passed in results:
        status = "PASS" if passed else "FAIL"
        passed_count += passed
        print(f"{question:<90} | {expected:<8} | {got:<9} | {status}")

    accuracy = passed_count / len(results) * 100
    print(f"\nOverall accuracy: {passed_count}/{len(results)} ({accuracy:.1f}%)")
    print("Summary:")
    print(f"Answered: {answered}")
    print(f"Abstained: {abstained}")
    if errors:
        print(f"Errors: {errors}")


if __name__ == "__main__":
    main()
