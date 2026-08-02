# CONTEXT

## End-to-end pass

The destination criterion of this effort (wayfinder map #7): LunaTranslator on a Windows PC calls the Annotation proxy over the LAN and displays enriched lines — translation first, then important-word annotations — verified by eyeball in live play, with per-line latency recorded. Excludes rigorous acceptance, scoring, or sentence-set testing. (The map-#1 criterion — one plain ja→zh translation end-to-end — was reached 2026-08-01.)

## Translation endpoint

The OpenAI-compatible HTTP interface this machine (MacBook) exposes (base URL ending in `/v1`). The only surface through which LunaTranslator connects to this project; the project itself ships no UI.

Two lines coexist (map #7): the **plain line** (Ollama direct, port 11435) and the **enriched line** (the Annotation proxy, port 11436), switchable by repointing LunaTranslator.

## Enriched line

The per-game-line response the Annotation proxy returns inside an ordinary chat completion: the zh-CN translation streams token-by-token from t=0; when the stream completes, a 12×― separator plus the bullet block appends in one delta — ・word※（reading）gloss per pick (deterministic kaikki first-sense glosses, with model-fallback glosses for flagged words baked in).

## Important word

A word in the source line picked for annotation by the deterministic selection pipeline (see Deterministic selection — the model no longer selects words); count capped (default 10). Sudachi, not the model, is the source of truth for its reading; unglossable words (Chinese-cognate gap, coinages) render as reading-only ※ bullets, polyphones as gloss+※; proper nouns and untagged game names are excluded (#18 live-play).

## Deterministic selection

The map-#13 replacement for model-picked words, decided 2026-08-02 ([ticket #16](https://github.com/TayYim/llm-translator/issues/16)); validated and amended by the prototype ([ticket #17](https://github.com/TayYim/llm-translator/issues/17), branch `prototype/selection-streaming`); landed in the live proxy with the #18 build (2026-08-02). Terms:

- **Candidate** — a Sudachi token eligible for annotation by POS: 普通名詞 (minus 数詞/代名詞 and a fixed 15-word formal-noun denylist: こと/もの/わけ/はず/ため/ところ/まま/ほう/うえ/うち/せい/つもり/とおり/かわり/たび), 動詞, 形容詞, 形状詞/一般, 副詞, 連体詞, 接続詞. Never: 感動詞, 助動詞, aux-stem 形状詞 (よう/そう/みたい), 助詞, 接尾辞, 固有名詞 (#18 live-play: name bullets flooded the cap, Sudachi name readings unreliable), glossless katakana unknowns (#18 live-play: untagged game names — リュシア/ロスカリファ; glossed loanwords like スパイス stay). Single tokens only. Known residue: kanji name fragments via listed nouns (六分街→分) and katakana-name/entry collisions (リン→磷).
- **Dedupe by lemma** (#17 amendment) — same-line same-`dictionary_form` annotates once, leftmost occurrence wins; later occurrences drop before tier ranking.
- **Unknown word** — a candidate no JLPT list knows; always qualifies regardless of the level threshold (carries unlisted advanced vocab, fantasy vocab, and slang by design).
- **Level threshold** — a listed candidate qualifies at its JLPT level or harder (default N4: N4–N1 in, N5 out); lookup order dictionary_form → normalized_form → surface, cross-level duplicates lowest-level-wins.
- **Tiebreak tiers** — when candidates exceed the cap (default 10): glossable unknowns first, then listed words N1→N4, then ※-only bullets; ties left-to-right, tail dropped.
- **Display** (#18 live-play amendments) — bullets render in LINE order (tiers decide only the cap cut), as lemma + lemma reading (戻る（もどる）, not 戻っ（もどっ）); OOV kanji words with no kana reading render （？）.
- **※** — "eyeball this one" (supersedes model-era needs_review): reading-only bullet when no kaikki gloss exists; gloss+※ on polyphones (reading unconfirmed). Gloss = kaikki first zh sense, keyed by `dictionary_form` only (#17 rejected a normalized_form rescue — register misses), cleaned per the #17 prototype's rules (decorations, POS prefixes incl. 自他五/名·他 サ variants, full-width romaji parentheticals, junk senses, packed numbered entries; form_of/soft-redirect/截斷形式 followed with pointer-target closure); flagged words take the model gloss instead — see Model-fallback gloss.
- **Chinese-cognate gap** (#17 fact) — kaikki structurally lacks Japanese entries for kanji words that exist as Chinese words (工場/膝/首/名); these fall to reading-only ※ bullets by design — the reading is the value for a zh reader.
- **Layout B** (#17 decision; timing amended by [#19](https://github.com/TayYim/llm-translator/issues/19)) — final arrangement: translation / 12×― / ・word※（reading）gloss bullets. The translation streams from t=0; the separator + full bullet block appends when the stream completes (model glosses baked in for flagged words). #17's "bullets render at t=0, translation streams in above" was voided by the append-only stream. Replaces layout A's "translation first, then bullets append".
- **Append-only stream** (#19 fact, verified in LunaTranslator `gptcommon.py`) — LunaTranslator accumulates SSE deltas; text already displayed cannot be revised or moved by the proxy. Constrains all streaming layout design: nothing can render above, or edit, already-sent text.
- **Model-fallback gloss** ([#19](https://github.com/TayYim/llm-translator/issues/19)) — the fix for context-wrong first senses on common polysemes (得意→勝利的，驕傲的, 通り→街道). A glossed pick is **flagged** when its kaikki entry carries ≥3 zh senses (env `ANNOTATION_GLOSS_FALLBACK_SENSES`; ~1.3 picks/line); flagged words take a model gloss written inside the composite translation call (words dictated, gloss text only, ≤20字). Per-word failure → the first-sense gloss stands. ※ reading-only picks are never flagged.

## Annotation proxy

The OpenAI-compatible HTTP service in front of Ollama that produces enriched lines: deterministic Sudachi/JLPT/kaikki selection (µs, offline) + one streamed Hy-MT2 call (translation always; context glosses only for the flagged words dictated in the prompt). Runs on its own LAN port alongside the plain line; on-demand and agent-operated, like the Hy-MT2 server. Gloss layer: `scripts/kaikki_index.py` (shared by the proxy and its index builder).

## Running the service

The Hy-MT2 server runs **on demand in the background — never at login** (user decision 2026-08-01, wayfinder #6). The user never runs it directly; agents start/stop it on request:

```
scripts/hymt2-server start    # bind 0.0.0.0:11435, warm hy-mt2-7b-q8 (pinned, keep_alive -1)
scripts/hymt2-server stop     # SIGTERM; model unloads, RAM freed
scripts/hymt2-server status   # pid, uptime, resident model, health
```

- LunaTranslator endpoint: `http://<mac-lan-ip>:11435/v1`, any non-empty API key, model `hy-mt2-7b-q8` (current LAN IP: `ipconfig getifaddr en0`).
- Pid + log: `~/.local/state/llm-translator/`.
- The Ollama desktop app stays installed (the `ollama` CLI symlinks into Ollama.app) but is never launched; 11435 cannot collide with its 11434.

## Running the annotation proxy

The enriched line (wayfinder #12) follows the same pattern — on-demand, agent-operated, never at login; it requires the Hy-MT2 server to be running:

```
scripts/annotation-server start    # bind 0.0.0.0:11436, requires hymt2-server up
scripts/annotation-server stop     # SIGTERM
scripts/annotation-server status   # pid, uptime, upstream health
```

- LunaTranslator endpoint: `http://<mac-lan-ip>:11436/v1`, any non-empty API key, model `hy-mt2-7b-q8` — same backend (大模型通用接口) as the plain line; repoint the URL to switch lines.
- Pid: `~/.local/state/llm-translator/proxy.pid`; log: `proxy.log` — one JSON line per request with per-line latency (`wall_s`, `ttfb_s`, `tok_per_s`), pick/flag detail, and gloss-block status — the latency watch-line's evidence feed.
- Tuning (env): `ANNOTATION_PROXY_PORT`, `ANNOTATION_UPSTREAM`, `ANNOTATION_WORD_CAP` (10), `ANNOTATION_LEVEL_THRESHOLD` (N4), `ANNOTATION_GLOSS_FALLBACK_SENSES` (3).
- Datasets (one-time agent setup): stephenmk JLPT `term_meta_bank_{1..5}.json` + kaikki compact index, both in `~/.local/share/llm-translator/`; (re)build the index with `.venv/bin/python scripts/kaikki_index.py build` (needs the kaikki-zh-ja extracts there, ~3s).

## Resident tier

The quantization tier (e.g. Q8_0 vs Q4_K_M) chosen for day-to-day running, decided from measured on-machine latency, memory, and translation feel.
