#!/usr/bin/env python3
"""Two-speed benchmark runner — scores the enriched line against the
reviewed working set (benchmark/hsr/references.jsonl). Wayfinder ticket #26
(part of map #20).

  .venv/bin/python scripts/benchmark.py select   # in-process, no model
  .venv/bin/python scripts/benchmark.py full     # over real HTTP to :11436/v1

**select** imports the annotation proxy in-process and runs only the
deterministic pipeline (Sudachi/JLPT/kaikki): pick-worthiness, readings,
kaikki glosses. No model, sub-second scoring, byte-stable run records —
the one to run on every code change.

**full** replays the entire 274-line core corpus (not just the ~100
referenced lines — #36: the live proxy carries a cross-line repeat window,
so unreferenced lines must still be sent to reproduce true adjacency;
skipping them would compress the window and misfire suppression) through
the live proxy exactly as LunaTranslator does (streaming chat completions),
slices the window out of proxy.log, and scores every axis including
translation and model-fallback glosses, for the referenced/gated lines only.
Run rarely; needs `scripts/annotation-server start` first.

Scoring rules (deterministic; calibrated against the 2026-08-28 baseline):

- **pick-worthiness** (unit: line) — every expected_picks word must appear
  among the rendered picks and every forbidden_picks word must be absent.
  Sparse references: unmentioned picks are not judged.
- **reading** (unit: matched expected pick) — rendered reading equals the
  reference reading exactly (71/71 exact on the baseline; no fuzzy rule
  needed).
- **gloss** (unit: matched expected pick) — rendered gloss matches the
  reference gloss by containment either way (verbatim; actual must be
  non-empty and >=2 chars to match by containment). Traditional-character
  and dictionary-definition glosses fail naturally because the references
  are simplified and short.
- **translation** (full only; unit: line) — no fixed threshold: a line
  hard-fails on empty/echo/unparsed output, otherwise the report shows
  similarity statistics and lists suspect (<0.40) lines for eyeball.
  Judged against the reference zh, never a gate by itself.

The **gate** (benchmark/hsr/gate.jsonl) holds frozen assertions only —
behaviours that have gone green and must never regress, promoted by a
reviewed editorial act after they pass, never before. Missing file = empty
gate. Exit status is 1 iff a gate assertion fails; report counts never
affect it (the gate is never red-by-default).

Each run archives benchmark/hsr/runs/<utc>-<speed>.jsonl (typed records:
run/line/gate) and a rendered report .md next to it, and diffs against the
latest previous run of the same speed.
"""

from __future__ import annotations

import argparse
import difflib
import importlib.machinery
import importlib.util
import json
import statistics
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CORPUS_DIR = ROOT / "benchmark/hsr"
LINES = CORPUS_DIR / "lines.jsonl"
REFERENCES = CORPUS_DIR / "references.jsonl"
GATE = CORPUS_DIR / "gate.jsonl"
RUNS = CORPUS_DIR / "runs"
PROXY_LOG = Path.home() / ".local/state/llm-translator/proxy.log"
ENDPOINT = "http://127.0.0.1:11436/v1"
MODEL = "hy-mt2-7b-q8"
SIM_SUSPECT = 0.40  # below this a translation is listed for eyeball, not "failed"


def load_refs() -> list[dict]:
    return [json.loads(l) for l in REFERENCES.read_text().splitlines() if l.strip()]


def load_core_corpus() -> list[str]:
    """Full core corpus, true chronological order (#36: the live proxy's
    cross-line repeat window needs genuine adjacency, not just the sparser
    working set)."""
    rows = [json.loads(l) for l in LINES.read_text().splitlines() if l.strip()]
    return [r["src"] for r in rows if r["tier"] == "core"]


def load_gate() -> list[dict]:
    if not GATE.exists():
        return []
    return [json.loads(l) for l in GATE.read_text().splitlines() if l.strip()]


# ---------------------------------------------------------------------------
# Scoring (pure functions — the contract the report and gate both use)
# ---------------------------------------------------------------------------
def norm_pick(w: str, r: str, g: str, surf: str) -> dict:
    return {"w": w, "r": r, "g": g or "", "surf": surf or w}


def match_pick(picks: list[dict], word: str) -> dict | None:
    """A reference word names a rendered bullet by lemma (display) or surface."""
    for p in picks:
        if p["w"] == word or p["surf"] == word:
            return p
    return None


def gloss_match(expected: str, actual: str) -> bool:
    """Containment either way, verbatim. References are the agreed rendered
    text (short, simplified), so traditional/dictionary-style glosses fail
    on their own; the >=2 floor stops one-char/empty actuals free-riding."""
    if not actual:
        return False
    return expected == actual or expected in actual or (len(actual) >= 2 and actual in expected)


def score_axes(ref: dict, picks: list[dict]) -> dict:
    missing, forbidden = [], []
    reading_bad, gloss_bad = [], []
    for ep in ref["expected_picks"]:
        p = match_pick(picks, ep["w"])
        if p is None:
            missing.append(ep["w"])
            continue  # reading/gloss of an absent pick are not judged
        if p["r"] != ep["r"]:
            reading_bad.append({"w": ep["w"], "exp": ep["r"], "act": p["r"]})
        if ep.get("g") and not gloss_match(ep["g"], p["g"]):
            gloss_bad.append({"w": ep["w"], "exp": ep["g"], "act": p["g"]})
    for fw in ref["forbidden_picks"]:
        if match_pick(picks, fw) is not None:
            forbidden.append(fw)
    return {
        "pick": {"pass": not missing and not forbidden, "missing": missing, "forbidden": forbidden},
        "reading": {"pass": not reading_bad, "n": len(ref["expected_picks"]) - len(missing), "bad": reading_bad},
        "gloss": {"pass": not gloss_bad, "n": len(ref["expected_picks"]) - len(missing), "bad": gloss_bad},
    }


def score_translation(ref: dict, zh: str, parse_ok: bool) -> dict:
    hard = None
    if not parse_ok:
        hard = "parse"
    elif not zh.strip():
        hard = "empty"
    elif zh.strip() == ref["src"].strip():
        hard = "echo"
    sim = None if hard else difflib.SequenceMatcher(None, ref["zh"], zh).ratio()
    return {"hard_fail": hard, "sim": None if sim is None else round(sim, 3),
            "suspect": sim is not None and sim < SIM_SUSPECT,
            "pass": hard is None and sim >= SIM_SUSPECT}


def score_gate_assertion(a: dict, picks: list[dict], zh: str | None) -> dict:
    bad = []
    for w in a.get("no_pick", []):
        if match_pick(picks, w) is not None:
            bad.append(f"forbidden pick present: {w}")
    for ep in a.get("pick", []):
        p = match_pick(picks, ep["w"])
        if p is None:
            bad.append(f"expected pick missing: {ep['w']}")
            continue
        if ep.get("r") and p["r"] != ep["r"]:
            bad.append(f"{ep['w']} reading {p['r']} != {ep['r']}")
        if ep.get("g") and not gloss_match(ep["g"], p["g"]):
            bad.append(f"{ep['w']} gloss {p['g']!r} !~ {ep['g']!r}")
    deferred = False
    for needle in a.get("zh_contains", []):
        if zh is None:
            deferred = True  # select tier has no translation — full checks this
        elif needle not in zh:
            bad.append(f"zh missing {needle!r}")
    return {"pass": not bad and not deferred, "deferred": deferred, "bad": bad}


# ---------------------------------------------------------------------------
# select tier — in-process deterministic pipeline, no model
# ---------------------------------------------------------------------------
def load_proxy_module():
    """Import scripts/annotation-proxy (extensionless) with its lexicons."""
    sys.path.insert(0, str(ROOT / "scripts"))  # the proxy imports kaikki_index
    path = ROOT / "scripts/annotation-proxy"
    loader = importlib.machinery.SourceFileLoader("annotation_proxy", str(path))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    t0 = time.perf_counter()
    mod.JLPT = mod.load_jlpt()
    mod.KAIKKI = mod.load_index()
    return mod, time.perf_counter() - t0


def run_select(refs: list[dict], gate: list[dict]) -> tuple[list[dict], list[dict], dict]:
    mod, load_s = load_proxy_module()
    t0 = time.perf_counter()

    def picks_of(src: str) -> list[dict]:
        picked, _n_suppressed, _us = mod.select_line(src)
        return [norm_pick(c["display"], c["display_reading"], c["gloss"], c["surface"])
                for c in picked]

    lines = []
    for ref in refs:
        lines.append({"src": ref["src"], "axes": score_axes(ref, picks_of(ref["src"]))})
    gate_recs = []
    for a in gate:
        gate_recs.append({"src": a["src"], "note": a.get("note", ""),
                          **score_gate_assertion(a, picks_of(a["src"]), None)})
    meta = {"load_s": round(load_s, 2), "score_s": round(time.perf_counter() - t0, 2),
            "word_cap": mod.WORD_CAP, "threshold": mod.THRESHOLD,
            "fallback_senses": mod.FALLBACK_SENSES}
    return lines, gate_recs, meta


# ---------------------------------------------------------------------------
# full tier — replay through the live proxy, slice proxy.log (#23 pattern)
# ---------------------------------------------------------------------------
def replay_one(src: str) -> None:
    payload = json.dumps({"model": MODEL, "stream": True,
                          "messages": [{"role": "user", "content": src}]}).encode()
    req = urllib.request.Request(
        f"{ENDPOINT}/chat/completions", data=payload,
        headers={"Content-Type": "application/json", "Authorization": "Bearer x"})
    with urllib.request.urlopen(req, timeout=120) as resp:
        for _ in resp:
            pass  # drain the SSE stream fully, like LunaTranslator would


def slice_log(start: str, end: str) -> dict[str, dict]:
    by_src = {}
    for l in PROXY_LOG.read_text(errors="replace").splitlines():
        try:
            d = json.loads(l)
        except json.JSONDecodeError:
            continue
        if "src" in d and start <= d.get("ts", "") <= end:
            by_src[d["src"]] = d
    return by_src


def run_full(refs: list[dict], gate: list[dict]) -> tuple[list[dict], list[dict], dict]:
    try:
        with urllib.request.urlopen(f"{ENDPOINT}/models", timeout=5) as resp:
            json.loads(resp.read())
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as e:
        raise SystemExit(f"proxy not answering at {ENDPOINT} ({e}) — "
                         f"start it: scripts/annotation-server start")
    # #36: replay the FULL core corpus in true order, not just the referenced
    # lines — the live proxy now carries a cross-line repeat window, and
    # skipping unreferenced lines would compress adjacency and misfire it.
    srcs = load_core_corpus()
    wanted = {r["src"] for r in refs} | {a["src"] for a in gate}
    missing_wanted = wanted - set(srcs)
    if missing_wanted:
        raise SystemExit(f"{len(missing_wanted)} reference/gate sources are not in "
                         f"the core corpus: {next(iter(missing_wanted))[:40]!r}")
    start = datetime.now(timezone.utc).isoformat(timespec="seconds")
    t0 = time.perf_counter()
    errors = 0
    for i, src in enumerate(srcs, 1):
        try:
            replay_one(src)
        except (urllib.error.URLError, TimeoutError) as e:
            errors += 1
            print(f"  [{i}/{len(srcs)}] ERROR: {e}", flush=True)
        if i % 10 == 0 or i == len(srcs):
            print(f"  [{i}/{len(srcs)}]", flush=True)
    end = datetime.now(timezone.utc).isoformat(timespec="seconds")
    records = slice_log(start, end)
    missing = [s[:40] for s in srcs if s not in records]
    if missing:
        print(f"WARNING: {len(missing)} lines have no proxy.log record in window "
              f"({errors} client errors): {missing[:3]}", flush=True)

    def picks_of(rec: dict) -> list[dict]:
        return [norm_pick(p["w"], p.get("r", ""), p.get("g", ""), p.get("surf", p["w"]))
                for p in rec.get("picks", [])]

    lines = []
    for ref in refs:
        rec = records.get(ref["src"])
        if rec is None:
            lines.append({"src": ref["src"], "error": "no-record"})
            continue
        axes = score_axes(ref, picks_of(rec))
        axes["translation"] = score_translation(ref, rec.get("zh", ""), bool(rec.get("parse_ok")))
        lines.append({"src": ref["src"], "axes": axes,
                      "wall_s": rec.get("wall_s"), "gloss_block": rec.get("gloss_block")})
    gate_recs = []
    for a in gate:
        rec = records.get(a["src"])
        if rec is None:
            gate_recs.append({"src": a["src"], "note": a.get("note", ""),
                              "pass": False, "deferred": False, "bad": ["no proxy.log record"]})
            continue
        gate_recs.append({"src": a["src"], "note": a.get("note", ""),
                          **score_gate_assertion(a, picks_of(rec), rec.get("zh", ""))})
    walls = sorted(l["wall_s"] for l in lines if l.get("wall_s") is not None)
    meta = {"replay_s": round(time.perf_counter() - t0, 1),
            "wall_s_median": round(statistics.median(walls), 2) if walls else None,
            "client_errors": errors, "endpoint": ENDPOINT}
    return lines, gate_recs, meta


# ---------------------------------------------------------------------------
# Report + diff
# ---------------------------------------------------------------------------
def clip(s: str, n: int = 46) -> str:
    s = s.replace("\n", "⏎")
    return s if len(s) <= n else s[: n - 1] + "…"


def previous_run(speed: str, before: Path | None) -> dict[str, dict] | None:
    files = sorted(RUNS.glob(f"*-{speed}.jsonl"))
    if before is not None:
        files = [f for f in files if f != before]
    if not files:
        return None
    prev = {}
    for l in files[-1].read_text().splitlines():
        d = json.loads(l)
        if d.get("type") == "line":
            prev[d["src"]] = d
    return prev


def axis_pass(line: dict, axis: str) -> bool | None:
    ax = line.get("axes", {}).get(axis)
    return None if ax is None else bool(ax.get("pass"))


def build_report(speed: str, ts: str, lines: list[dict], gate_recs: list[dict],
                 meta: dict, prev: dict[str, dict] | None) -> str:
    ok = [l for l in lines if "axes" in l]
    out = [f"# HSR benchmark — {speed} — {ts}", ""]
    cfg = " · ".join(f"{k}={v}" for k, v in meta.items() if v is not None)
    out += [f"corpus: {len(ok)}/{len(lines)} working-set lines scored · {cfg}", ""]

    # gate first: it is the only red that stops anything
    n_deferred = sum(1 for g in gate_recs if g["deferred"])
    n_gfail = sum(1 for g in gate_recs if not g["pass"] and not g["deferred"])
    if not gate_recs:
        out += ["gate: empty (assertions are promoted only after they pass)", ""]
    else:
        out += [f"gate: {len(gate_recs) - n_deferred - n_gfail} pass / {n_gfail} FAIL"
                + (f" / {n_deferred} deferred to full" if n_deferred else ""), ""]
        for g in gate_recs:
            if not g["pass"] and not g["deferred"]:
                out.append(f"- ❌ {g['note'] or clip(g['src'])} — {'; '.join(g['bad'])}")

    def tally(scored: list[dict], axis: str) -> tuple[int, int]:
        """(passed, total). pick/translation count lines; reading/gloss count
        matched expected picks (an absent pick can't be judged on those axes)."""
        if axis in ("reading", "gloss"):
            total = sum(l["axes"][axis]["n"] for l in scored)
            bad = sum(len(l["axes"][axis]["bad"]) for l in scored)
            return total - bad, total
        return sum(1 for l in scored if axis_pass(l, axis)), len(scored)

    axes = ["pick", "reading", "gloss"] + (["translation"] if speed == "full" else [])
    prev_ok = [pl for pl in (prev or {}).values() if "axes" in pl]
    out += ["", "## Axes", "", "| axis | pass | total | Δ vs prev |", "| --- | --- | --- | --- |"]
    for axis in axes:
        passed, total = tally(ok, axis)
        delta = "—"
        if prev is not None:
            p_passed, p_total = tally(prev_ok, axis)
            delta = f"{passed - p_passed:+d} (was {p_passed}/{p_total})"
        out.append(f"| {axis} | {passed} | {total} | {delta} |")

    newly = {a: {"fail": [], "fixed": []} for a in axes}
    if prev is not None:
        for l in ok:
            pl = prev.get(l["src"])
            if pl is None or "axes" not in pl:
                continue
            for a in axes:
                was, now = axis_pass(pl, a), axis_pass(l, a)
                if a in ("reading", "gloss") and (not l["axes"][a]["n"] or not pl["axes"].get(a, {}).get("n")):
                    continue
                if was and not now:
                    newly[a]["fail"].append(l["src"])
                elif was is False and now:
                    newly[a]["fixed"].append(l["src"])
        moved = {a: v for a, v in newly.items() if v["fail"] or v["fixed"]}
        out += ["", "## Movement vs previous run", ""]
        if not moved:
            out.append("(none)")
        for a, v in moved.items():
            for s in v["fail"]:
                out.append(f"- newly failing [{a}]: {clip(s)}")
            for s in v["fixed"]:
                out.append(f"- fixed [{a}]: {clip(s)}")
    else:
        out += ["", f"_no previous {speed} run — this run anchors future diffs_"]

    out += ["", "## Offending lines", ""]
    for l in ok:
        ax = l["axes"]
        bits = []
        if ax["pick"]["missing"]:
            bits.append("missing expected: " + ", ".join(ax["pick"]["missing"]))
        if ax["pick"]["forbidden"]:
            bits.append("forbidden present: " + ", ".join(ax["pick"]["forbidden"]))
        for b in ax["reading"]["bad"]:
            bits.append(f"reading {b['w']}: {b['act']} ≠ {b['exp']}")
        for b in ax["gloss"]["bad"]:
            bits.append(f"gloss {b['w']}: got 「{b['act'] or '—'}」, want 「{b['exp']}」")
        if speed == "full":
            t = ax["translation"]
            if t["hard_fail"]:
                bits.append(f"translation hard fail: {t['hard_fail']}")
            elif t["suspect"]:
                bits.append(f"translation suspect: sim {t['sim']}")
        if bits:
            out.append(f"- {clip(l['src'])}")
            out.append(f"  - " + "\n  - ".join(bits))
    if speed == "full":
        sims = [l["axes"]["translation"]["sim"] for l in ok
                if l["axes"]["translation"]["sim"] is not None]
        if sims:
            sims.sort()
            out += ["", "## Translation similarity vs reference", "",
                    f"median {statistics.median(sims):.2f} · "
                    f"p10 {sims[len(sims) // 10]:.2f} · "
                    f"suspect (<{SIM_SUSPECT}): {sum(1 for s in sims if s < SIM_SUSPECT)}/{len(sims)}",
                    "", "Similarity is an eyeball aid, not a pass bar — phrasing-different "
                        "good translations score low; the hard checks are empty/echo/parse."]
    else:
        out += ["", "_translation not measured in select (no model) — run `full`._"]
    return "\n".join(out) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("speed", choices=["select", "full"])
    ap.add_argument("--limit", type=int, help="score only the first N references (smoke)")
    args = ap.parse_args()

    refs = load_refs()[: args.limit]
    gate = load_gate()
    ts = datetime.now(timezone.utc).isoformat(timespec="seconds")
    print(f"{args.speed}: scoring {len(refs)} references, {len(gate)} gate assertions …",
          flush=True)
    if args.speed == "select":
        lines, gate_recs, meta = run_select(refs, gate)
    else:
        lines, gate_recs, meta = run_full(refs, gate)

    if args.limit:
        print(build_report(args.speed, ts, lines, gate_recs, meta, None))
        print(f"(smoke — --limit {args.limit}: not archived, no diff)")
        return 1 if any(not g["pass"] and not g["deferred"] for g in gate_recs) else 0

    RUNS.mkdir(exist_ok=True)
    run_path = RUNS / f"{ts.replace(':', '')}-{args.speed}.jsonl"
    with run_path.open("w") as f:
        f.write(json.dumps({"type": "run", "speed": args.speed, "ts": ts, **meta},
                           ensure_ascii=False) + "\n")
        for l in lines:
            f.write(json.dumps({"type": "line", **l}, ensure_ascii=False) + "\n")
        for g in gate_recs:
            f.write(json.dumps({"type": "gate", **g}, ensure_ascii=False) + "\n")

    prev = previous_run(args.speed, run_path)
    report = build_report(args.speed, ts, lines, gate_recs, meta, prev)
    report_path = run_path.with_suffix(".md")
    report_path.write_text(report)
    print(report)
    print(f"run archived: {run_path}\nreport: {report_path}")

    gate_failed = any(not g["pass"] and not g["deferred"] for g in gate_recs)
    return 1 if gate_failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
