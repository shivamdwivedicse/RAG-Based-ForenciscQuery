"""Build and save the local document index."""

from collections import Counter
from pathlib import Path

from rag import build_index, load_documents, save_index


def main() -> None:
    data_dir = Path("data")
    files = sorted(
        path
        for path in data_dir.rglob("*")
        if path.is_file() and path.suffix.lower() in {".txt", ".csv"}
    )
    chunks = load_documents(str(data_dir))
    index = build_index(chunks)
    save_index(index, chunks)

    chunks_per_file = Counter(chunk["source_file"] for chunk in chunks)
    print(f"Files: {len(files)}")
    print(f"Total chunks: {len(chunks)}")
    print("Chunks per file:")
    for path in files:
        print(f"  {path.name}: {chunks_per_file[path.name]}")


if __name__ == "__main__":
    main()
