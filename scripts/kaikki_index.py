#!/usr/bin/env python3
"""kaikki ja->zh gloss layer for the annotation proxy (map #13, tickets #16/#17/#19).

Single source of truth for the gloss text machinery, shared by the live proxy
(scripts/annotation-proxy) and the one-time index builder (this file's CLI).
The cleaning/lookup logic is ported VERBATIM from the #17 prototype
(scripts/selection-prototype on branch prototype/selection-streaming) — the
user validated its output on 206 real game lines; do not "improve" it here.

The proxy cannot pre-filter kaikki rows per line like the prototype did, so
the builder below precomputes a COMPACT index: per headword, per row, exactly
what runtime lookup needs — cleaned first gloss + form_of pointer (first_gloss
applied at build time), soft-redirect target, hiragana readings (the
disambiguator), and the zh sense count (the #19 fallback flag input).

Build (once, or after re-downloading the extracts):

    .venv/bin/python scripts/kaikki_index.py build

Reads   ~/.local/share/llm-translator/kaikki-zh-ja-{simplified,traditional}.jsonl
Writes  ~/.local/share/llm-translator/kaikki-compact-index.json
"""

from __future__ import annotations

import json
import os
import re
import sys
import time
from pathlib import Path

DATA = Path(os.environ.get("LLM_TRANSLATOR_DATA", Path.home() / ".local/share/llm-translator"))
INDEX_PATH = DATA / "kaikki-compact-index.json"
SCHEMA = 2

SOURCES = ("kaikki-zh-ja-simplified.jsonl", "kaikki-zh-ja-traditional.jsonl")


def kata_to_hira(text: str) -> str:
    """Deterministic katakana -> hiragana via unicode offset."""
    return "".join(chr(ord(c) - 0x60) if 0x30A1 <= ord(c) <= 0x30F6 else c for c in text)


# ---------------------------------------------------------------------------
# Gloss cleaning (verbatim from the #17 prototype's clean_gloss)
# ---------------------------------------------------------------------------
JUNK_GLOSS = re.compile(r"以下[詞词]條尚未[創创]建|尚未[創创]建")
DECOR_RE = re.compile(r"^[〈【\[][^〉】\]]*[〉】\]]\s*")  # 〈初代〉【しょだい】 prefix
HEADWORD_RUBY_RE = re.compile(r"^[一-鿿぀-ヿー・\d]+【[^】]*】\s*")  # 魔界【まかい】 prefix
POS_PREFIX_RE = re.compile(r"^[（(][^)）]{1,8}[)）]\s*[：:]\s*")  # (形容詞)： prefix
ECHO_PREFIX_RE = re.compile(r"^[\wー・]+[：:]\s*")  # headword echo: 大体： / 下さい：
ROMAJI_RE = re.compile(r"[\(（][a-zA-ZāīūēōĀĪŪĒŌ\s]{2,}[\)）]")
# dictionary metadata leaking as parentheticals (#29): 月 （一年級漢字）, 枠 （常用漢字）
METADATA_RE = re.compile(r"[（(][^()）]{0,10}[漢汉]字[^()）]{0,10}[)）]")
# zh-dictionary-style packed entries: "他五 1. 想，认为。 <例>…。 2. 觉得…"
# #28 closed three gaps: 一段 classes are TWO chars (自下一, not 自下), 形动 is
# written simplified as often as 形動, and the separator arrives mojibake'd as
# "?" (名?自サ) as well as ·/・.
_CONJ = r"(?:[五カガサタナバマラワザダ]|[上下][一二三四])"
_POS_UNIT = rf"(?:(?:自他|自|他)\s*{_CONJ}|名|副|形|形動|形动|感|連体|接頭|接尾|助|代)"
POS_ABBR_RE = re.compile(rf"^(?:{_POS_UNIT}(?:[·・?](?:{_POS_UNIT}))?\s+)+")
NUMBERED_RE = re.compile(r"^1\s*[.、]\s*(.+?)(?:\s+2\s*[.、].*)?$")


def clean_gloss(text: str, headword: str | None = None) -> str | None:
    """One-line gloss, or None if the 'gloss' is junk (not-yet-created note).
    Strips: 例 examples, 〈word〉【reading】 decorations, (POS)： prefixes,
    headword echoes (大体：), romaji parentheticals."""
    if JUNK_GLOSS.search(text):
        return None
    text = re.sub(r"^例[^\n]*", "", text).strip()
    text = re.split(r"[。；;]\s*例", text)[0]
    prev = None
    while prev != text:
        prev = text
        text = DECOR_RE.sub("", text)
        text = HEADWORD_RUBY_RE.sub("", text)
    text = POS_PREFIX_RE.sub("", text)
    text = ROMAJI_RE.sub("", text)
    text = METADATA_RE.sub("", text)
    if headword:
        text = re.sub(rf"^{re.escape(headword)}\s*[：:]\s*", "", text)
    text = ECHO_PREFIX_RE.sub("", text) if "：" in text[:12] or ":" in text[:12] else text
    # packed zh-dict entries are newline-separated ("他五\n1. 想，认为。\n例…\n2. …"):
    # flatten, strip POS abbr, keep first numbered sense, cut example sentences
    text = re.sub(r"\s*\n\s*", " ", text)
    text = POS_ABBR_RE.sub("", text)
    m = NUMBERED_RE.match(text)
    if m:
        text = m.group(1)
    text = re.split(r"。\s", text)[0]
    text = re.sub(r"\s+", " ", text).strip(" 。；;，,")
    return text or None


def first_gloss(row: dict) -> tuple[str | None, str | None]:
    """Return (gloss, form_of_target) for the row's first usable zh sense."""
    senses = row.get("senses") or []
    if not senses:
        return None, None
    word = row.get("word")
    for s0 in senses[:2]:  # first sense, else second if first is junk
        for raw in (s0.get("glosses") or [])[:2]:
            gloss = clean_gloss(raw, headword=word)
            if gloss:
                form_of = None
                for fo in s0.get("form_of") or []:
                    form_of = fo.get("word")
                    break
                return gloss, form_of
    # glosses all junk/absent — still surface a form_of pointer if present
    for fo in (senses[0].get("form_of") or []):
        return None, fo.get("word")
    return None, None


TRUNC_RE = re.compile(r"^(.+?)的截[斷断]形式")

# ---------------------------------------------------------------------------
# Runtime lookup over compact rows: {"g", "fo", "red", "rd", "ns"}
# (Same control flow as the prototype's lookup_gloss; first_gloss/redirects/
# reading extraction were front-loaded into the build.)
# ---------------------------------------------------------------------------

def lookup_gloss(word: str, reading_hira: str | None, index: dict[str, list[dict]],
                 _depth: int = 0) -> tuple[str | None, str]:
    """Returns (gloss or None, note). Follows redirect / form_of / 截斷形式 once each."""
    rows = index.get(word)
    if not rows:
        return None, "no-entry"
    # soft-redirect rows (ヤバい→やばい): follow the pointer
    if _depth < 2:
        for r in rows:
            if r["red"]:
                g2, note = lookup_gloss(r["red"], reading_hira, index, _depth + 1)
                return g2, (f"redirect→{r['red']}" if g2 else note)
    # reading disambiguator: prefer rows whose sounds match Sudachi's reading
    if len(rows) > 1 and reading_hira:
        matched = [r for r in rows if reading_hira in r["rd"]]
        if matched:
            rows = matched
    gloss = None
    form_of = None
    for r in rows:
        gloss, form_of = r["g"], r["fo"]
        if gloss or form_of:
            break
    if form_of and _depth < 2:
        g2, note = lookup_gloss(form_of, None, index, _depth + 1)
        if g2:
            return g2, f"form_of→{form_of}"
    if gloss:
        m = TRUNC_RE.match(gloss)
        if m and _depth < 2:
            g2, note = lookup_gloss(m.group(1), None, index, _depth + 1)
            if g2:
                return g2, f"截斷形式→{m.group(1)}"
            return None, f"截斷形式→{m.group(1)} (expansion unglossed)"
        return gloss, ""
    return None, "no-gloss"


def zh_sense_count(word: str, index: dict[str, list[dict]], _depth: int = 0) -> int:
    """#19 fallback flag input: zh senses summed across the entry's rows,
    redirects followed. A zh sense = a sense object carrying >=1 gloss string
    (calibrated against #19's counts: いらっしゃい=3, 得意=5, 一応=5, 通り=8)."""
    rows = index.get(word)
    if not rows:
        return 0
    if _depth < 2:
        for r in rows:
            if r["red"]:
                return zh_sense_count(r["red"], index, _depth + 1)
    return sum(r["ns"] for r in rows)


def load_index(path: Path = INDEX_PATH) -> dict[str, list[dict]]:
    payload = json.loads(path.read_text())
    if payload.get("schema") != SCHEMA:
        raise SystemExit(f"{path}: schema {payload.get('schema')} != {SCHEMA} — "
                         f"rebuild: .venv/bin/python scripts/kaikki_index.py build")
    return payload["words"]


# ---------------------------------------------------------------------------
# Builder
# ---------------------------------------------------------------------------

def _compact_row(row: dict) -> dict:
    gloss, form_of = first_gloss(row)
    return {
        "g": gloss,
        "fo": form_of,
        "red": (row.get("redirects") or [None])[0],
        "rd": [kata_to_hira(s["other"]) for s in row.get("sounds") or [] if s.get("other")],
        "ns": sum(1 for s in row.get("senses") or [] if s.get("glosses")),
    }


def build() -> None:
    words: dict[str, list[dict]] = {}
    t0 = time.perf_counter()
    total = 0
    for name in SOURCES:
        path = DATA / name
        if not path.exists():
            sys.exit(f"missing {path} — download per docs/research/jazh-dictionary.md")
        with path.open() as f:
            for line in f:
                try:
                    row = json.loads(line)
                except json.JSONDecodeError:
                    continue
                w = row.get("word")
                if not w:
                    continue
                words.setdefault(w, []).append(_compact_row(row))
                total += 1
        print(f"{name}: {total} rows so far, {len(words)} headwords "
              f"({time.perf_counter() - t0:.1f}s)", flush=True)
    payload = {"schema": SCHEMA, "built": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
               "source_rows": total, "words": words}
    tmp = INDEX_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
    tmp.rename(INDEX_PATH)
    mb = INDEX_PATH.stat().st_size / 1e6
    print(f"wrote {INDEX_PATH} ({mb:.1f} MB, {len(words)} headwords from {total} rows "
          f"in {time.perf_counter() - t0:.1f}s)")


if __name__ == "__main__":
    if sys.argv[1:] == ["build"]:
        build()
    else:
        sys.exit(__doc__)
