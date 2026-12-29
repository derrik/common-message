"""Copy one finite JSONL file into another; demonstration only."""
import argparse
import os
from pathlib import Path

from .jsonl import JsonlSource, JsonlSink


def copy_file(source_path: str | Path, sink_path: str | Path) -> int:
    source_path = Path(source_path)
    sink_path = Path(sink_path)
    if source_path.resolve() == sink_path.resolve() or (
        sink_path.exists() and os.path.samefile(source_path, sink_path)
    ):
        raise ValueError("Source and sink must be different files")
    count = 0
    with JsonlSource(source_path) as source, JsonlSink(sink_path) as sink:
        while (delivery := source.read()) is not None:
            sink.write(delivery.message)
            count += 1
    return count


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source")
    parser.add_argument("sink")
    args = parser.parse_args()
    try:
        count = copy_file(args.source, args.sink)
    except (ValueError, OSError) as exc:
        parser.exit(1, f"JSONL demonstration failed: {exc}\n")
    print(f"Copied {count} records (appended; not a durable delivery guarantee)")


if __name__ == "__main__":
    main()
