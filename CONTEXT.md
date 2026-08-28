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

- **Candidate** — a Sudachi token eligible for annotation by POS: 普通名詞 (minus 数詞/代名詞 and a fixed 15-word formal-noun denylist: こと/もの/わけ/はず/ため/ところ/まま/ほう/うえ/うち/せい/つもり/とおり/かわり/たび), 動詞, 形容詞, 形状詞/一般, 副詞, 連体詞, 接続詞. Never: pure Latin-script fragments, including single letters and romaji-like OCR/UI residue (`c`, `V`, `ANVI`, `taa`; #30), the explicit function-word denylist ない/ずっと/そう/もし/まさか/どんな (#27: they consume the cap or carry grammar notes), **auxiliary verbs** — 動詞,非自立可能 immediately preceded by the 助詞 て/で, i.e. ～てくれる/～ておく/～ておる (#28: grammar, not vocabulary; the て/で precondition is load-bearing — Sudachi tags genuine main verbs 非自立可能 too), 感動詞, 助動詞, aux-stem 形状詞 (よう/そう/みたい), 助詞, 接尾辞, 固有名詞 (#18 live-play: name bullets flooded the cap, Sudachi name readings unreliable), glossless katakana unknowns (#18 live-play: untagged game names — リュシア/ロスカリファ; glossed loanwords like スパイス stay). Single tokens only. Known residue: kanji name fragments via listed nouns (六分街→分) and katakana-name/entry collisions (リン→磷).
- **Dedupe by lemma** (#17 amendment) — same-line same-`dictionary_form` annotates once, leftmost occurrence wins; later occurrences drop before tier ranking.
- **Unknown word** — a candidate no JLPT list knows; always qualifies regardless of the level threshold (carries unlisted advanced vocab, fantasy vocab, and slang by design).
- **Level threshold** — a listed candidate qualifies at its JLPT level or harder (default N4: N4–N1 in, N5 out); lookup order dictionary_form → normalized_form → surface, cross-level duplicates lowest-level-wins.
- **Tiebreak tiers** — when candidates exceed the cap (default 10): glossable unknowns first, then listed words N1→N4, then ※-only bullets; ties left-to-right, tail dropped.
- **Display** (#18 live-play amendments) — bullets render in LINE order (tiers decide only the cap cut), as lemma + lemma reading (戻る（もどる）, not 戻っ（もどっ）); OOV kanji words with no kana reading render （？）.
- **※** — "eyeball this one" (supersedes model-era needs_review): reading-only bullet when no gloss survives (unglossable + model failure, or a degraded shape violation); gloss+※ on polyphones (reading unconfirmed). Gloss = kaikki first zh sense, keyed by `dictionary_form` only (#17 rejected a normalized_form rescue — register misses), cleaned per the #17 prototype's rules (decorations, POS prefixes incl. 自他五/名·他 サ variants, full-width romaji parentheticals, junk senses, packed numbered entries; form_of/soft-redirect/截斷形式 followed with pointer-target closure); flagged words take the model gloss instead — see Model-fallback gloss.
- **Chinese-cognate gap** (#17 fact; stance amended #29) — kaikki structurally lacks Japanese entries for kanji words that exist as Chinese words (工場/膝/首/名). #17's reading-only-by-design stance predates model glosses: these picks are absent-gloss shape violations and take a model gloss when the model writes one, reading-only ※ on failure.
- **Layout B** (#17 decision; timing amended by [#19](https://github.com/TayYim/llm-translator/issues/19)) — final arrangement: translation / 12×― / ・word※（reading）gloss bullets. The translation streams from t=0; the separator + full bullet block appends when the stream completes (model glosses baked in for flagged words). #17's "bullets render at t=0, translation streams in above" was voided by the append-only stream. Replaces layout A's "translation first, then bullets append".
- **Append-only stream** (#19 fact, verified in LunaTranslator `gptcommon.py`) — LunaTranslator accumulates SSE deltas; text already displayed cannot be revised or moved by the proxy. Constrains all streaming layout design: nothing can render above, or edit, already-sent text.
- **Model-fallback gloss** ([#19](https://github.com/TayYim/llm-translator/issues/19), extended #29) — the fix for context-wrong first senses on common polysemes (得意→勝利的，驕傲的, 通り→街道). A pick is **flagged** when its kaikki entry carries ≥3 zh senses (env `ANNOTATION_GLOSS_FALLBACK_SENSES`), its gloss is a shape violation, or its lemma is a **kana lemma** (#28); flagged words take a model gloss written inside the composite translation call (words dictated, gloss text only, ≤8字 comma-separated equivalents). Per-word failure → purely sense-flagged words keep the first-sense gloss; shape-routed words follow the shape-violation ladder. Unglossable picks are flagged too — "※ reading-only picks are never flagged" is void.
- **Cross-line repeat suppression** ([#36](https://github.com/TayYim/llm-translator/issues/36)) — a lemma already rendered within the trailing `ANNOTATION_REPEAT_WINDOW` (default 5) lines is dropped before tier ranking (suppressed outright, not demoted to the last tier), freeing its cap slot for an unseen word rather than re-teaching the same bullet. Measured against the working set: rendered-bullet residue was 5.3%/7.9%/10.8% of picks at N=3/5/10 (candidate-level pre-filter figures from #31 were roughly double, 12%/17%/23%) — enough to land, not enough to justify demotion's extra complexity (the cap rarely binds, so demoting a repeat to the last tier is usually a no-op; suppression is the mechanism that actually frees the slot). Session-only in-memory state on the live proxy; never reset on a scene or session boundary, because LunaTranslator sends bare lines with no such signal to reset on — a known, accepted limitation. The benchmark `select` tier and any reuse of `select()`/`select_line()` without `track_history=True` score each line in isolation, matching how the working set's references were authored; the `full` tier replays the whole core corpus (not just the referenced lines) so the live window sees true adjacency.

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
- Pid: `~/.local/state/llm-translator/proxy.pid`; log: `proxy.log` — one JSON line per request with per-line latency (`wall_s`, `ttfb_s`, `tok_per_s`), pick/flag detail, and gloss-block status, plus the rendered output (`zh`, `tail`, per-pick `r`/`g`) so a quality complaint can be evidenced after the fact (#21) — the latency watch-line's evidence feed.
- Tuning (env): `ANNOTATION_PROXY_PORT`, `ANNOTATION_UPSTREAM`, `ANNOTATION_WORD_CAP` (10), `ANNOTATION_LEVEL_THRESHOLD` (N4), `ANNOTATION_GLOSS_FALLBACK_SENSES` (3), `ANNOTATION_REPEAT_WINDOW` (5).
- Datasets (one-time agent setup): stephenmk JLPT `term_meta_bank_{1..5}.json` + kaikki compact index, both in `~/.local/share/llm-translator/`; (re)build the index with `.venv/bin/python scripts/kaikki_index.py build` (needs the kaikki-zh-ja extracts there, ~3s).

## Resident tier

The quantization tier (e.g. Q8_0 vs Q4_K_M) chosen for day-to-day running, decided from measured on-machine latency, memory, and translation feel.

## Benchmark corpus

The sampled set of real game lines the translator is judged against, taken from live play rather than written by hand. The first and currently only one is the HSR corpus (`benchmark/hsr/`), sampled from the 2026-08-27 evening session ([ticket #20](https://github.com/TayYim/llm-translator/issues/20)). Lines that are strict prefixes of a longer line are dropped as LunaTranslator mid-typewriter sends, not as distinct inputs. Terms:

- **Core corpus** — the clean lines; measures translation and annotation quality.
- **Noisy corpus** — the OCR-damaged lines (half-kana misreads ニヤー/にやんこ, Latin fragments V/c/Lv/anvi); measures robustness only. Never carries a reference translation — a garbled half-line has no correct output — only defensive assertions.
- **Working set** — the ~100 core lines carrying reviewed references. The rest of the corpus is archived unlabeled; a line without a reference is not a failure, it is simply unmeasured.
- **Reference** — the agreed-correct output for one line: a zh translation plus *sparse* `expected_picks` (authored only where someone holds an opinion, never a complete invented pick list). Authored by the agent and reviewed by the user in batches of ~25 as rendered markdown tables, compiled to JSONL; the JSONL is generated, never hand-edited. See [ADR-0001](docs/adr/0001-authored-references.md).
- **Context-dependent line** — a line whose reference could only be written by reading neighbouring lines, and which the line-at-a-time proxy therefore cannot reach. The class the rolling-context-window question was gated on ([ticket #31](https://github.com/TayYim/llm-translator/issues/31), decided 2026-08-28): **the working set contains none**, and the reason is structural rather than lucky — ja→zh preserves deixis, so あいつ→那家伙, こいつら→它们, ここ→这里 are correct without knowing the referent, and Chinese has no gender or number agreement to force a choice. Not a field in the reference data: `context_dependent` was hardcoded `False` by the compiler and read by nothing, so it was removed as false evidence; the four batch drafts state the judgement in prose instead. The term survives as the name of what was ruled out — and it un-rules-out on a target-language change (ja→en breaks the mechanism outright: あいつ must become he/she/they).
- **Scoring axes** — in order: *pick-worthiness* (should this word be a bullet at all — function words, name fragments and OCR junk are failures), *reading*, *gloss*, *translation*. Ordered because a perfect gloss on a word that should not be there is still a wasted line on screen.
- **Usable gloss** — right sense, ≤8 characters, comma-separated equivalents. A dictionary definition (列車 → 用火車頭拖動車廂…) and a traditional-character tautology (観察 → 觀察) are failures even when accurate; the reader has two seconds.
- **Shape violation** (#29) — a final kaikki-side gloss that is absent, over 8 characters, written in traditional characters, the same word as the lemma after script normalization, or dictionary-metadata residue (（常用漢字） class). Violating picks are flagged and take a model gloss like the #19 sense-flagged words; authored game-term plain glosses are exempt. On model failure a shape-legal script-converted form may stand; otherwise the bullet degrades to reading-only ※ — the known-bad first-sense never renders. Sense-suspect words (≥3 senses, kana lemma) keep the #19 first-sense-stand ladder.
- **Kana lemma** (#28) — an all-hiragana lemma. It is a reading with no kanji to disambiguate the kaikki headword, so the first sense collides with an unrelated word at near-total rate (ほぼ → 保姆, ふと → 肥胖, かす → （酒）糟, ごめん → 允许，准许) *without* violating the usable-gloss shape. Suspect, not known-bad: kana lemmas are always flagged, but the first sense stands on model failure. Also incidentally covers segmentation debris whose fragment glosses fine (しょう from しょうがない → 背).
- **Report** — per-axis counts with the offending lines, diffed against the previous run. The thing that gets read.
- **Frozen assertion** — a specific behaviour that has gone green and must never regress (`三月なのか` never yields a 月 bullet). The gate covers only these; assertions are promoted into it after they pass, never before, so the gate is never red-by-default.

## Game glossary

The per-game term table (`games/hsr/terms`, sourced from the official zh localization and user-verified) that teaches the pipeline this game's proper nouns and coined terms. Feeds two places: a Sudachi user-dictionary, so names stop being shredded into common-noun fragments (三月 → 月, 仙舟 → 仙+舟), and a term table in the translation prompt. Named per-game from the outset; there is exactly one game and no switching mechanism — a second game is a new directory, not a refactor.

A game term that is also an ordinary word keeps its **plain** gloss in the bullet (列車 → 列车) and its game rendering in the translation (星穹列车) — the bullets teach Japanese, not the game's Chinese wiki. Pure names with no linguistic content (三月なのか, ルアン·メエイ) are suppressed from bullets entirely.

- **大丽花** — the canonical zh-CN rendering of the character name `ダリア`.
  OCR may truncate it to `リア`; both source forms denote the same proper name,
  render as **大丽花**, and are suppressed from bullets.
- **翁法罗斯** — the canonical zh-CN rendering of the game-setting name
  `オンパロス`; preserve it in translation and suppress it from bullets.
- **帕姆** — the canonical zh-CN rendering of the character name `パム`.
  This proper name is suppressed from bullets.
- **黑塔** — the canonical zh-CN rendering of the character and space-station
  name `ヘルタ`; preserve it in translation and suppress it from bullets.
- **阮·梅** — the canonical zh-CN rendering of the character name
  `ルアン·メエイ`; preserve it in translation and suppress it from bullets.
- **星际和平公司** — the canonical zh-CN rendering of
  `スターピースカンパニー`; preserve it in translation and suppress it from
  bullets.
- **终末** — the canonical zh-CN game rendering of `終焉`; where the source
  names the Path or its fate, preserve **终末** in translation.  Its ordinary
  vocabulary bullet, when selected, is **终结**.
- **无名客** — the canonical zh-CN rendering of `ナナシビト`; preserve it in
  translation and suppress it from bullets.
- **匹诺康尼** — the canonical zh-CN rendering of `ピノコニー`; preserve it in
  translation and suppress it from bullets.
- **星核猎手** — the canonical zh-CN rendering of `星核ハンター`; preserve it
  in translation and suppress it from bullets.
