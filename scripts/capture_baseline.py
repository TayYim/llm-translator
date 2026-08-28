#!/usr/bin/env python3
"""Replay benchmark/hsr/lines.jsonl through the Annotation proxy (:11436/v1)
exactly as LunaTranslator does, and freeze the result as a baseline archive.

Sends each archived line as a single streaming chat completion (matching
LunaTranslator's request shape); the proxy's own request log
(~/.local/state/llm-translator/proxy.log) already records the rendered
output and per-line latency (#21), so this script just drives the replay
and then slices that window out of proxy.log into a frozen baseline file.

See wayfinder ticket #23 (part of map #20).
"""
import json
import statistics
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LINES = ROOT / "benchmark/hsr/lines.jsonl"
PROXY_LOG = Path.home() / ".local/state/llm-translator/proxy.log"
ENDPOINT = "http://127.0.0.1:11436/v1/chat/completions"
MODEL = "hy-mt2-7b-q8"


def replay_one(src: str) -> None:
    payload = json.dumps({
        "model": MODEL,
        "messages": [{"role": "user", "content": src}],
        "stream": True,
    }).encode()
    req = urllib.request.Request(
        ENDPOINT, data=payload,
        headers={"Content-Type": "application/json", "Authorization": "Bearer x"},
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        for _ in resp:
            pass  # drain the SSE stream fully, like LunaTranslator would


def main() -> None:
    lines = [json.loads(l) for l in LINES.read_text().splitlines()]
    start = datetime.now(timezone.utc).isoformat(timespec="seconds")
    print(f"replaying {len(lines)} lines through {ENDPOINT} ...", flush=True)
    errors = 0
    for i, rec in enumerate(lines, 1):
        try:
            replay_one(rec["src"])
        except (urllib.error.URLError, TimeoutError) as e:
            errors += 1
            print(f"  [{i}/{len(lines)}] ERROR: {e}", flush=True)
        if i % 25 == 0 or i == len(lines):
            print(f"  [{i}/{len(lines)}]", flush=True)
    end = datetime.now(timezone.utc).isoformat(timespec="seconds")

    log_records = []
    for l in PROXY_LOG.read_text(errors="replace").splitlines():
        l = l.strip()
        if not l:
            continue
        try:
            d = json.loads(l)
        except json.JSONDecodeError:
            continue  # non-JSON tracebacks/access lines share this stream
        if "src" not in d:
            continue
        if start <= d["ts"] <= end:
            log_records.append(d)

    if len(log_records) != len(lines):
        print(f"WARNING: replayed {len(lines)} lines ({errors} client errors) "
              f"but captured {len(log_records)} log records in window "
              f"[{start}, {end}]", flush=True)

    out_path = ROOT / f"benchmark/hsr/baseline_{start[:10]}.jsonl"
    with out_path.open("w") as f:
        for src_rec, log_rec in zip(lines, log_records):
            frozen = {"tier": src_rec["tier"], **log_rec}
            f.write(json.dumps(frozen, ensure_ascii=False) + "\n")

    walls = sorted(r["wall_s"] for r in log_records if r.get("wall_s") is not None)
    if walls:
        median = statistics.median(walls)
        p90 = walls[int(len(walls) * 0.9)]
        print(f"{len(log_records)} lines: wall_s median={median:.2f}s p90={p90:.2f}s", flush=True)

    print(f"baseline written to {out_path}", flush=True)


if __name__ == "__main__":
    main()
