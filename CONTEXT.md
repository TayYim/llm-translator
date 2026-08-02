# CONTEXT

## End-to-end pass

The destination criterion of this effort (wayfinder map #7): LunaTranslator on a Windows PC calls the Annotation proxy over the LAN and displays enriched lines — translation first, then important-word annotations — verified by eyeball in live play, with per-line latency recorded. Excludes rigorous acceptance, scoring, or sentence-set testing. (The map-#1 criterion — one plain ja→zh translation end-to-end — was reached 2026-08-01.)

## Translation endpoint

The OpenAI-compatible HTTP interface this machine (MacBook) exposes (base URL ending in `/v1`). The only surface through which LunaTranslator connects to this project; the project itself ships no UI.

Two lines coexist (map #7): the **plain line** (Ollama direct, port 11435) and the **enriched line** (the Annotation proxy, its own port), switchable by repointing LunaTranslator.

## Enriched line

The per-game-line response the Annotation proxy returns inside an ordinary chat completion: zh-CN translation first, then annotations for the line's important words — each word's reading (Sudachi-verified) plus a one-line Chinese gloss.

## Important word

A word in the source line selected by the model for annotation; count capped (cap fixed at the prototype). Sudachi, not the model, is the source of truth for its reading; OOV / proper nouns / polyphones are marked `needs_review` rather than guessed.

## Annotation proxy

The OpenAI-compatible HTTP service in front of Ollama that produces enriched lines: one composite Hy-MT2 call (translation + word selection + gloss) merged with deterministic Sudachi linguistics. Runs on its own LAN port alongside the plain line; on-demand and agent-operated, like the Hy-MT2 server.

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

## Resident tier

The quantization tier (e.g. Q8_0 vs Q4_K_M) chosen for day-to-day running, decided from measured on-machine latency, memory, and translation feel.
