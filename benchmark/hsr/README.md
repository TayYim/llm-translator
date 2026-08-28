# HSR benchmark corpus

Sampled from a live-play session with LunaTranslator pointed at the Annotation
proxy, 2026-08-27 12:31–14:18 UTC (`~/.local/state/llm-translator/proxy.log`).
See `CONTEXT.md`'s **Benchmark corpus** entry for the domain terms used below,
and [wayfinder ticket #22](https://github.com/TayYim/llm-translator/issues/22)
(part of [map #20](https://github.com/TayYim/llm-translator/issues/20)) for
how this extraction was scoped.

Regenerate with `.venv/bin/python scripts/extract_hsr_corpus.py`.

## Files

- **`lines.jsonl`** — the 373 archived lines, in original chronological
  order, each `{ts, src, tier, reasons, seen_at}`. `tier` is `core` or
  `noisy`; `reasons` explains a `noisy` call (empty for `core`); `seen_at`
  lists every timestamp this exact `src` was sent at in the window (almost
  always one entry — two lines repeat verbatim).
- **`dropped.jsonl`** — the 132 lines dropped as strict prefixes of a longer
  line in the same window (LunaTranslator mid-typewriter sends, not distinct
  inputs), each `{ts, src, seen_at, absorbed_by}` pointing at the longer line
  that superseded it. Kept, not discarded — evidence for a LunaTranslator
  send-policy question, not a reference source.
- **`reference-drafts/`** — reviewed Markdown batches. These are the
  human-review source of truth for the working set.
- **`references.jsonl`** — the generated working-set references. Each record
  has `{src, zh, expected_picks, forbidden_picks, context_dependent}`; never
  edit it by hand. Regenerate with `.venv/bin/python
  scripts/compile_references.py` and verify with the same command plus
  `--check`.
- **`gate.jsonl`** — the frozen-assertion gate: behaviours that have gone
  green and must never regress, one JSON object per line,
  `{src, note, no_pick?, pick?, zh_contains?}` (`pick` entries `{w, r?, g?}`;
  `zh_contains` is checked by the `full` speed only — `select` reports it as
  deferred). Assertions are promoted in only *after* they pass, by a reviewed
  editorial act, never before — the gate is never red-by-default. An empty
  file is an empty gate.
- **`runs/`** — archived benchmark runs, `<utc>-<speed>.jsonl` (typed
  `run`/`line`/`gate` records) plus the rendered `<utc>-<speed>.md` report.
  The runner diffs each run against the latest previous run of the same
  speed.

505 distinct `src` values → 132 dropped as prefixes → 373 lines archived.

## Benchmark runner (ticket #26)

```
.venv/bin/python scripts/benchmark.py select   # in-process, no model — every code change
.venv/bin/python scripts/benchmark.py full     # live via :11436/v1 — rarely; needs the proxy up
```

`select` imports the annotation proxy in-process and scores the working set
through the deterministic pipeline only: pick-worthiness, readings, kaikki
glosses. `full` replays the working set as streaming chat completions and
scores everything, adding translation (hard checks empty/echo/parse plus
Similarity statistics; no fixed pass bar) and model-fallback glosses. The
report lists per-axis pass counts and every offending line; exit status is 1
iff a gate assertion fails. Scoring rules are documented in the runner's
docstring.

## Core vs. noisy

Tiering is a heuristic, not a hand review: a line is **noisy** if it contains
a Latin letter (every Latin fragment observed in this window — `V`, `C`,
`Lv`, `TAA`, `ANVI`, `UAU`, `ST`, ... — is OCR/UI-capture junk, never
genuine dialogue), a half-kana misread bigram (`ちや`/`ちよ`/`にや`/`じや`/...,
covering `ちやった`, `にやんこ`, `ニヤーニヤー`-style damage), or a Sudachi
mode-C tokenization with ≥25% out-of-dictionary morphemes. Everything else
is **core**.

Known gaps, left for reference authoring ([ticket #25](https://github.com/TayYim/llm-translator/issues/25))
to catch rather than solved here:

- `でしよ` (small-tsu-less `でしょ` misread) isn't caught — the`しよ`/`しや`
  bigrams were deliberately excluded because they collide with the volitional
  `-しよう` form and would over-trigger.
- A few UI/settings-menu captures with no Latin letters and low OOV
  (`セット1\n一を選択した後...`, `犬態にするいいえ\n作上下反転いいえ`) land in
  `core` — they're not OCR-damaged, just not dialogue. The sparse-reference
  scheme (see `docs/adr/0001-authored-references.md`) means they simply won't
  get authored a reference.
