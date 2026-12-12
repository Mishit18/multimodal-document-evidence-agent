import argparse
import json
from pathlib import Path

from evidencegraph.indexing import build_sqlite_index


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--processed-root", type=Path, default=Path("data/processed/sec"))
    parser.add_argument("--output", type=Path, default=Path("data/index/evidence.db"))
    parser.add_argument("--manifest", type=Path, default=Path("data/manifests/sec_filings.json"))
    args = parser.parse_args()
    counts = build_sqlite_index(args.processed_root, args.output, args.manifest)
    print(json.dumps({"output": args.output.as_posix(), **counts}, indent=2))


if __name__ == "__main__":
    main()
