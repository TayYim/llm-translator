#!/usr/bin/env python3
"""Build the checked-in HSR Sudachi user dictionary from games/hsr/terms."""

from __future__ import annotations

import csv
import json
import tempfile
from pathlib import Path

import sudachidict_core
from sudachipy import sudachipy

ROOT = Path(__file__).resolve().parent.parent
TERMS = ROOT / "games/hsr/terms"
OUTPUT = ROOT / "games/hsr/terms.dic"
SYSTEM = Path(sudachidict_core.__file__).parent / "resources/system.dic"


def main() -> None:
    terms = json.loads(TERMS.read_text())
    with tempfile.TemporaryDirectory() as tmp:
        source = Path(tmp) / "terms.csv"
        with source.open("w", newline="") as f:
            writer = csv.writer(f)
            for term in terms:
                pos2 = "固有名詞" if term["selection"] == "suppress" else "普通名詞"
                # The Sudachi source format has 18 fields.  These are immutable
                # nouns, so the dictionary form and split fields are all '*'.
                # A low cost is intentional: it must beat the core dictionary's
                # split of a short game name such as 三月 into 三 + 月.
                writer.writerow([term["ja"], 4786, 4786, 1000, term["ja"], "名詞",
                                 pos2, "一般", "*", "*", "*", term["reading"],
                                 term["ja"], "*", "*", "*", "*", "*"])
        if OUTPUT.exists():
            OUTPUT.unlink()
        sudachipy.build_user_dic(system=SYSTEM, lex=[source], output=OUTPUT,
                                 description="llm-translator HSR terms")
    print(OUTPUT)


if __name__ == "__main__":
    main()
