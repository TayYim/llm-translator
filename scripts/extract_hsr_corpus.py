#!/usr/bin/env python3
"""Extract and dedupe the 2026-08-27 HSR live-play session into benchmark/hsr/.

Reads ~/.local/state/llm-translator/proxy.log, isolates the 2026-08-27
12:31-14:18 UTC session, and:

  1. Dedupes strict prefixes (LunaTranslator mid-typewriter sends) against
     the longer line they belong to.
  2. Tiers the survivors into core (clean) / noisy (OCR-damaged: half-kana
     misreads, Latin fragments) per CONTEXT.md's Benchmark corpus terms.
  3. Archives both, plus the dropped prefixes, with original timestamps.

See wayfinder ticket #22 (part of map #20) and benchmark/hsr/README.md for
the tiering heuristic's rationale and known limitations.
"""
import json
import re
from pathlib import Path

from sudachipy import Dictionary, Tokenizer

PROXY_LOG = Path.home() / ".local/state/llm-translator/proxy.log"
OUT_DIR = Path(__file__).resolve().parent.parent / "benchmark/hsr"
WINDOW_PREFIXES = ("2026-08-27T12", "2026-08-27T13", "2026-08-27T14")

# Half-kana bigrams where a small kana was OCR-misread as its big counterpart
# (にゃんこ -> にやんこ, ちゃった -> ちやった, ニャーニャー -> ニヤーニヤー).
# Deliberately excludes bigrams that collide with common grammar at morpheme
# boundaries (によ: による/により/によって; じよ: 同じように; しよ/しや: volitional
# -しよう) -- those would false-positive far more than they'd catch.
NOISY_BIGRAMS = [
    "ちや", "ちゆ", "ちよ", "にや", "にゆ", "じや", "ぎや", "びや", "ぴや",
    "チヤ", "チユ", "チヨ", "ニヤ", "ニユ", "ジヤ", "ギヤ", "ビヤ", "ピヤ",
]
BIGRAM_PAT = re.compile("|".join(NOISY_BIGRAMS))
LATIN_PAT = re.compile(r"[A-Za-z]")
OOV_RATIO_THRESHOLD = 0.25

_dic = Dictionary()
_tokenizer = _dic.create()
_MODE_C = Tokenizer.SplitMode.C


def oov_ratio(text):
    morphemes = list(_tokenizer.tokenize(text, _MODE_C))
    if not morphemes:
        return 0.0
    oov = sum(1 for m in morphemes if m.dictionary_id() < 0)
    return oov / len(morphemes)


def classify(text):
    """Return a list of noisy-tier reasons, empty if the line is core."""
    reasons = []
    if LATIN_PAT.search(text):
        reasons.append("latin")
    m = BIGRAM_PAT.search(text)
    if m:
        reasons.append(f"bigram:{m.group()}")
    ratio = oov_ratio(text)
    if ratio >= OOV_RATIO_THRESHOLD:
        reasons.append(f"oov:{ratio:.2f}")
    return reasons


def load_window():
    records = []
    with PROXY_LOG.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue  # traceback noise interleaved by the stdlib http server
            ts = rec.get("ts")
            if ts and ts.startswith(WINDOW_PREFIXES) and "src" in rec:
                records.append(rec)
    return records


def main():
    records = load_window()

    seen_at = {}
    for rec in records:
        seen_at.setdefault(rec["src"], []).append(rec["ts"])
    for ts_list in seen_at.values():
        ts_list.sort()

    distinct = sorted(seen_at)
    absorbers = {
        s: next(t for t in distinct if t != s and t.startswith(s))
        for s in distinct
        if any(t != s and t.startswith(s) for t in distinct)
    }
    kept = [s for s in distinct if s not in absorbers]

    lines = []
    for s in kept:
        reasons = classify(s)
        lines.append({
            "ts": seen_at[s][0],
            "src": s,
            "tier": "noisy" if reasons else "core",
            "reasons": reasons,
            "seen_at": seen_at[s],
        })
    lines.sort(key=lambda r: r["ts"])

    dropped = []
    for s, absorbed_by in absorbers.items():
        dropped.append({
            "ts": seen_at[s][0],
            "src": s,
            "seen_at": seen_at[s],
            "absorbed_by": absorbed_by,
        })
    dropped.sort(key=lambda r: r["ts"])

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    with (OUT_DIR / "lines.jsonl").open("w", encoding="utf-8") as f:
        for rec in lines:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    with (OUT_DIR / "dropped.jsonl").open("w", encoding="utf-8") as f:
        for rec in dropped:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    n_core = sum(1 for r in lines if r["tier"] == "core")
    n_noisy = sum(1 for r in lines if r["tier"] == "noisy")
    print(f"records in window: {len(records)}")
    print(f"distinct src: {len(distinct)}")
    print(f"dropped (strict prefixes): {len(absorbers)}")
    print(f"archived lines: {len(lines)} (core={n_core}, noisy={n_noisy})")


if __name__ == "__main__":
    main()
