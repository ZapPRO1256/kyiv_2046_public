"""CLI entry point: ``python -m etl.run --input ... --db ...``."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from etl.pipeline import run_pipeline


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Validate and upsert Kyiv building records into SQLite."
    )
    parser.add_argument("--input", required=True, type=Path, help="GeoJSON/JSON/CSV input")
    parser.add_argument("--db", required=True, type=Path, help="SQLite database path")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("."),
        help="Directory for rejected.json, conflicts.json and summary.json",
    )
    args = parser.parse_args(argv)

    try:
        result = run_pipeline(args.input, args.db, args.output_dir)
    except Exception as exc:  # noqa: BLE001 - surface a clean CLI error
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    summary = result.summary
    print(
        "total={total} inserted={inserted} updated={updated} "
        "unchanged={unchanged} rejected={rejected} conflicts={conflicts} "
        "duplicates={duplicates} business_key_collisions={business_key_collisions}".format(
            **summary
        )
    )
    if summary.get("error"):
        print(f"ERROR: {summary['error']}", file=sys.stderr)
    return result.exit_code


if __name__ == "__main__":
    raise SystemExit(main())
