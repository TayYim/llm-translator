# CONTEXT

## End-to-end pass

The destination criterion of this effort: LunaTranslator on a Windows PC calls this machine's deployed Translation endpoint over the LAN and successfully returns one Japanese → Simplified Chinese translation. Excludes rigorous acceptance, scoring, or sentence-set testing.

## Translation endpoint

The OpenAI-compatible HTTP interface this machine (MacBook) exposes (base URL ending in `/v1`). The only surface through which LunaTranslator connects to this project; the project itself ships no UI.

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
