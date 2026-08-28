#!/usr/bin/env python3
"""Compile reviewed HSR reference batches into benchmark/hsr/references.jsonl.

The Markdown batches are the human-review artifact.  This script is the only
writer for the generated JSONL, and it refuses incomplete batches or a source
line that is not in the core corpus.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
CORPUS = ROOT / "benchmark/hsr/lines.jsonl"
BATCHES = ROOT / "benchmark/hsr/reference-drafts"
OUTPUT = ROOT / "benchmark/hsr/references.jsonl"
ROW = re.compile(r"^\|\s*(\d+)\s*\|(.*)\|(.*)\|(.*)\|\s*$")
BULLET = re.compile(r"^・(.+?)（(.+?)）(.+)$")


def fail(message: str) -> None:
    raise ValueError(message)


def core_sources() -> list[str]:
    rows = [json.loads(line) for line in CORPUS.read_text().splitlines()]
    return [row["src"] for row in rows if row["tier"] == "core"]


def reviewed_rows(path: Path) -> list[dict[str, object]]:
    text = path.read_text()
    if "## Review outcome" not in text:
        fail(f"{path}: batch has not been approved")

    rows: list[dict[str, object]] = []
    for line in text.splitlines():
        match = ROW.match(line)
        if not match:
            continue
        number, source, translation, review = match.groups()
        parts = [part.strip() for part in review.strip().split("<br>")]
        picks: list[dict[str, str]] = []
        forbidden: list[str] = []
        for part in parts:
            if part == "—":
                continue
            if part.startswith("assert: no"):
                forbidden.extend(re.findall(r"`([^`]+)`", part))
                continue
            bullet = BULLET.match(part)
            if not bullet:
                fail(f"{path}: row {number} has an unparseable review item: {part}")
            word, reading, gloss = bullet.groups()
            picks.append({"w": word, "r": reading, "g": gloss})
        rows.append(
            {
                "src": source.strip(),
                "zh": translation.strip(),
                "expected_picks": picks,
                "forbidden_picks": forbidden,
                "context_dependent": False,
            }
        )
    if len(rows) != 25:
        fail(f"{path}: expected 25 rows, found {len(rows)}")
    return rows


def compile_references() -> str:
    batches = sorted(BATCHES.glob("batch-*.md"))
    if not batches:
        fail(f"no review batches found in {BATCHES}")

    corpus_order = core_sources()
    corpus_set = set(corpus_order)
    references = [row for batch in batches for row in reviewed_rows(batch)]
    sources = [row["src"] for row in references]
    if len(sources) != len(set(sources)):
        fail("a reference source appears more than once")
    unknown = set(sources) - corpus_set
    if unknown:
        fail(f"reference source is not a core corpus line: {next(iter(unknown))!r}")

    order = {source: index for index, source in enumerate(corpus_order)}
    references.sort(key=lambda row: order[row["src"]])
    return "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in references)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check", action="store_true", help="fail if generated JSONL is stale"
    )
    args = parser.parse_args()

    try:
        compiled = compile_references()
    except ValueError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1

    if args.check:
        if not OUTPUT.exists() or OUTPUT.read_text() != compiled:
            print(f"error: {OUTPUT} is stale; run {Path(__file__).name}", file=sys.stderr)
            return 1
        print(f"references up to date: {len(compiled.splitlines())}")
        return 0

    OUTPUT.write_text(compiled)
    print(f"wrote {OUTPUT}: {len(compiled.splitlines())} references")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
