# LunaTranslator ↔ OpenAI-compatible endpoint: exact consumption contract

Research ticket #8. Purpose: define the exact surface an annotation-proxy must
implement so that LunaTranslator (Windows PC) can consume enriched chat-completion
content from `http://<mac-lan-ip>:11435/v1` (today: Ollama serving Hy-MT2).

**Primary source:** `HIllya51/LunaTranslator`, shallow clone at commit
`052d40fa0679afea5447fb398a4443b0ca394767` (2026-08-01). All paths below are
relative to that repo root; line numbers refer to that commit. Official docs:
<https://docs.lunatranslator.org> (source in the same repo under `docs/`).

---

## 1. Which backend(s) cover a custom OpenAI-compatible endpoint, and the exact HTTP request

### Backends

Two translator backends POST to a user-configured OpenAI-compatible URL:

1. **`chatgpt-3rd-party`**, UI name **"大模型通用接口"** (LLM general interface) —
   the generic, fully prompt-configurable backend.
   - Registration: `src/LunaTranslator/defaultconfig/config.json:1644-1650`
     (`"name": "大模型通用接口"`, `"is_gpt_like": true`).
   - Implementation: `src/LunaTranslator/translator/chatgpt-3rd-party.py:5`
     (class `TS(gptcommon)`, i.e. all logic lives in `translator/gptcommon.py`).
   - Default settings: `src/LunaTranslator/defaultconfig/translatorsetting.json:400-432`.
   - The UI offers preset API URLs in a dropdown (OpenRouter, groq, Mistral, x.ai,
     **Ollama** `http://127.0.0.1:11434`, Moonshot, Zhipu, Spark, Qianfan, cerebras,
     MiniMax, …): `src/LunaTranslator/defaultconfig/static_data.json:500-619`
     (`API_URL_PRESETS`). A free-text URL is equally accepted (docs:
     `docs/zh/guochandamoxing.md` "参数说明 → API接口地址",
     <https://docs.lunatranslator.org/zh/guochandamoxing.html>).

2. **`sakura`** ("特定离线翻译模型", specialized offline translation models) —
   OpenAI-compatible POST with model-publisher-fixed prompts; has a dedicated
   `prompt格式` combo including **Hy-MT2** (also auto-detected when the model name
   contains "hy-mt2").
   - Registration: `config.json:1907-1914`. Settings incl. `prompt_version_1` combo
     `auto / Hy-MT2 / GalTransl / SakuraLLM …`: `translatorsetting.json:736-834`.
   - Implementation: `src/LunaTranslator/translator/sakura_base.py`
     (Hy-MT2 message builder at lines 159-198; auto-detect at lines 219-236;
     POST at lines 238-272).
   - Docs: `docs/zh/guochandamoxing.md` "特定离线翻译模型" — "该接口专为这类需要专用prompt格式的模型而来。因此本接口不提供用户自定义的prompt设置" (this interface does NOT allow user prompt customization; Hy-MT2 is listed as a supported model).

Because the Hy-MT2 prompt is *not* user-editable in the `sakura` backend and our
proxy needs a composite instruction (see Q5), **`chatgpt-3rd-party` (大模型通用接口)
is the relevant backend for the proxy** — and it is almost certainly the one already
in use, since it is the only generic way to point LunaTranslator at an arbitrary
`/v1` endpoint. The rest of this report focuses on `gptcommon` behavior; sakura
differences are noted where they matter.

### URL construction

`APIType.__init__` classifies the URL; anything not matching Gemini/Claude/Azure/
Qianfan/Aliyun-dashscope/cohere/mistral special cases is `APIType.openai`
(`src/LunaTranslator/myutils/utils.py:902-951`). `finalurl()` (utils.py:953-967):

- If the URL already ends with `/chat/completions`, it is used verbatim.
- If it ends with `#`, the `#` is stripped and the URL used verbatim.
- Otherwise any trailing `/chat/completions` is removed, then `checkv1()`
  (utils.py:888-894) appends `/v1` **unless the URL already ends with `/v1`..`/v9`**
  (comment: "傻逼豆包大模型是非要v3，不是v1 / 智谱AI v4" — this exists precisely for
  non-v1 providers), then `/chat/completions` is appended.

So `http://<mac>:11435/v1` → `http://<mac>:11435/v1/chat/completions`.
**LunaTranslator only ever calls the Chat Completions endpoint; the OpenAI
`/v1/responses` API is not used anywhere** (grep for `responses` in
`src/LunaTranslator` finds only an unrelated Google Cloud Vision field).

### Exact request (chatgpt-3rd-party)

`gptcommon.translate`, `src/LunaTranslator/translator/gptcommon.py:298-327`:

- Method: `POST`, `requests.Session.post(url, headers=headers, json=_json,
  stream=usingstream)` (gptcommon.py:325-327).
- Headers: `createheaders` (gptcommon.py:256-272) — `Authorization: Bearer <key>`
  **only if a key is configured** (comment: "部分白嫖接口可以不填，填了反而报错");
  plus any user-defined extra headers from "其他参数" (see Q1-extras). Multiple keys
  separated by `|` are round-robined (`myutils/commonbase.py:54-66`; docs
  `docs/zh/guochandamoxing.md` details box). `requests` adds its usual
  `Content-Type: application/json`, `User-Agent: python-requests/…`.
- Body: `common_create_gpt_data` (`myutils/utils.py:1046-1080`):

  | field | when sent | default (chatgpt-3rd-party) |
  |---|---|---|
  | `model` | always | `""` (user-filled; combo can be refreshed from `GET /v1/models`) |
  | `messages` | always | system + optional context pairs + user (+ optional assistant prefill); see Q5 |
  | `temperature` | always | `0` |
  | `max_tokens` (or `max_completion_tokens` when `use_max_completion_tokens` on) | always | `1024` |
  | `stream` | **only when 流式输出 is on** (`"stream": true`; the key is *absent* otherwise, never `false`) | on |
  | `top_p` | when `top_p_use` (default on) | `0.3` |
  | `frequency_penalty` | only if `frequency_penalty_use` | `0` |
  | `repetition_penalty` | only if `repetition_penalty_use` | `0` |
  | `reasoning_effort` | only if `reasoning_effort_use` | `"medium"` |
  | `thinking.type` → `thinking: {"type": …}` | only if `thinking.type.use` | `"disabled"` |
  | arbitrary extras | via `customparams` ("其他参数") | none |

  (Defaults from `translatorsetting.json:400-432`; body assembly
  utils.py:1046-1080.) Note `n` and `stop` are present but commented out
  (utils.py:1052-1054).

- Model-list refresh button: `GET <base>/models` with the Bearer header, expects
  `{"data":[{"id":…},…]}` (`common_list_models`, utils.py:1020-1050). A 404 raises
  "API接口地址填写错误，或者当前平台不支持自动获取模型列表" — the user can still type
  the model name manually.

- `customparams` ("其他参数"): the user can inject arbitrary body keys (typed as
  number/int/bool/JSON-or-Python-eval) and arbitrary headers
  (`gui/customparams.py:159-189`, `getcustombodyheaders`).

### sakura (特定离线翻译模型) differences

Same endpoint/headers/body builder, but (translatorsetting.json:724-744,
sakura_base.py:238-272): `Temperature 0.6`, `top_p 0.8`, **`repetition_penalty: 1`
sent by default** (`repetition_penalty_use: true`), no `SECRET_KEY` field (no
Authorization header; `createheaders` called with empty key, sakura_base.py:253-259),
Hy-MT2 prompt hard-coded as a single `user` message (no system message):
`将以下文本翻译成{中文},注意只需要输出翻译后的结果,不要额外解释:\n\n{query}`
(sakura_base.py:162-168). **A proxy that wants to serve the sakura backend must
tolerate `repetition_penalty` and must be prepared for key-less requests.**

## 2. Streaming

- **SSE streaming is the default**: `"流式输出": true` in the default config
  (`translatorsetting.json:411` for chatgpt-3rd-party, :727 for sakura). It is a
  plain UI switch; docs: "开启后，将以流式增量显示模型输出的内容，否则会在模型完整输出后一次性显示所有内容"
  (`docs/zh/guochandamoxing.md` 参数说明 → 流式输出).
- When on, the body gets `"stream": true` (utils.py:1059-1060) and the HTTP read is
  streamed (`stream=True`, gptcommon.py:326). Parsing: `parsestreamresp`
  (gptcommon.py:197-222) → `stream_event_parser` (gptcommon.py:25-41), a minimal SSE
  reader: skips blank lines, requires the `data: ` prefix, terminates on
  `data: [DONE]`, `json.loads` each payload. `commonparseresponse_good`
  (gptcommon.py:43-110) then reads `choices[0].delta.content` /
  `delta.reasoning_content` per chunk and stops on a `finish_reason` chunk with no
  content. Reasoning content is folded into a `thinking N ...` placeholder and
  `<think>…</think>` segments are hidden by default (`hidethinking` defaults True,
  gptcommon.py:328).
- **Non-stream response to a streaming request: NOT tolerated.** If the server
  answers a `stream:true` request with a plain JSON body (200,
  `application/json`), `stream_event_parser` iterates the body lines, finds no
  `data: ` prefix, skips every line, and the accumulated message stays `""`
  (gptcommon.py:25-41, 49-50). `translate` then hits
  `if not (respmessage and …): return` (gptcommon.py:342-343) — silent empty
  translation, no error surfaced. (The status≠200 guard at gptcommon.py:205-210
  only raises for non-200 non-SSE responses.)
- **Stream response to a non-streaming request: NOT tolerated.** With 流式输出 off,
  the response is parsed with `response.json()` expecting
  `choices[0].message.content` (`common_parse_normal_response_1`, utils.py:1169-1190);
  an SSE body fails JSON parsing and raises an exception shown as a translator error.
- **Verdict: the proxy must echo the client's mode.** It should inspect the
  request's `stream` field (present-and-true ⇒ SSE chunks +
  `data: [DONE]`; absent ⇒ single JSON completion). Both are part of the
  OpenAI-compatible contract anyway; Ollama already does this.

## 3. Rendering of multi-line response text

The overlay is a webview; translation text is delivered URL-encoded to JS
`create_internal_text` (`gui/rendertext/webview.py:197-206`, `:270-302`).

- **Default path (markdown2html off):** JS sets `ele.innerText = text` and adds the
  class `lunatranslator_wrap`, whose CSS is `white-space: pre-wrap`
  (`htmlcode/uiwebview/mainui.html:338-346` `maybesethtml`, and `:130-138`).
  Consequences:
  - `\n` in the response **renders as a real line break** — a response formatted as
    `译文\n見落とす（みおとす）：忽略…` displays as two lines.
  - Markdown is **not** interpreted and HTML is **not** parsed or stripped — it is
    shown verbatim as text (`innerText`, so markup appears literally).
  - No truncation, no line limit, no escaping surprises in the overlay itself; the
    overlay auto-grows to content height (`safe_calllunaheightchange`,
    mainui.html:676-677).
- **HTML path (markdown2html on, default off):** `gptcommon` converts the full
  message with `NativeUtils.Markdown2Html` and prefixes `LUNASHOWHTML`
  (gptcommon.py:101-103, 338-340; option default `markdown2html: false`,
  translatorsetting.json:428; UI name "转换Markdown为HTML",
  translatorsetting.json:450-454). The webview then uses `innerHTML`
  (webview.py:298-302, mainui.html:339-341). Unless the user enables this, keep
  the payload plain text.
- **History window** (`htmlcode/uiwebview/transhist.html:88-130`): live entries use
  `sent.innerText = sentence` (line 104); bulk-loaded history escapes HTML via
  `escapeHtml` (lines 110-111, 121-125). Newlines survive only if the source string
  contains them; both paths treat the text as plain text unless it starts with
  `LUNASHOWHTML` (lines 101-102, 124). So history also shows the enriched text
  verbatim, multi-line.
- One caveat: `maybesethtml` applies `pre-wrap` only in the non-HTML path; in
  Firefox-based webview fallback it is `white-space: pre` (mainui.html:134-138) —
  long unbroken lines would not wrap there, but normal CJK sentences wrap fine at
  character boundaries. [INFERENCE: the installed app uses the Chromium WebView2 on
  Windows, where `pre-wrap` applies.]

## 4. Post-processing hooks on translator responses

There are **two distinct pipelines**; only the second touches translator output:

1. **文本处理 (POSTSOLVE)** — `myutils/post.py:357-417`, invoked on the **source
   (hook) text before translation** (`LunaTranslator.py:604-606`), not on results.
   Contains `stringreplace` (regex-capable, post.py:213-220), `lines_threshold_1`
   ("截取指定行数"), `mypost.py` custom Python, etc. Per-game overrides possible
   (post.py:364-378). **Not applicable to our use** (it would alter the sentence
   sent to the model).
2. **翻译优化 / translation-result hooks** — modules in `transoptimi/`, applied in
   `solveaftertrans` (`LunaTranslator.py:460-472`) to the finished result
   **before** it is displayed, appended to history, stored, or read by TTS
   (`LunaTranslator.py:882` fix → `:902` display → `:907-909` history →
   `:919` `currenttranslate_1 = res` → `:931` TTS):
   - **翻译结果修正 (`transerrorfix`)**: user-maintained find/replace list applied to
     the translation result. Each entry is a dict `{key, value, regex, escape,
     whole-word, case-sensitive}`; when `regex` is true the key is used as a Python
     regex and the value as the replacement (so `\1` groups work), via
     `parsemayberegexreplace` (`myutils/utils.py:591-612`; hook code
     `transoptimi/transerrorfix.py:34-36`; enable flag `globalconfig.transoptimi.
     transerrorfix`, config.json:294). Global and per-game dictionaries
     (transerrorfix.py:40-54). Docs: `docs/zh/transoptimi.md`
     "翻译结果修正 — 在翻译完毕后，可以对翻译的结果进行一定的修正，并可以使用整个表达式进行复杂的修正"
     (<https://docs.lunatranslator.org/zh/transoptimi.html#anchor-transerrorfix>).
   - **自定义优化 (`myprocess`)**: arbitrary user Python with
     `process_after(self, res, context)` (`transoptimi/myprocess.py:9-14`,
     template `src/LunaTranslator/template/myprocess.py:5-7`).
   - Also `专有名词翻译 (noundict)` placeholder restoration
     (`transoptimi/noundict.py:121-124`).

   **Answer to the sub-question:** yes — a `transerrorfix` regex such as
   `^.*\n` → `` (keep only the last line) or `\n.*$` with DOTALL off can reduce the
   enriched text to just the translation line. But the hook runs **before display,
   history AND TTS alike** (`LunaTranslator.py:882-931`) — it cannot keep the full
   text in the overlay while stripping it for history/TTS. The only downstream-only
   hook is TTS-side: `ttsrepair` applies a separate `tts_repair_regex` list
   (`LunaTranslator.py:970-980`, called at `:1056`) when reading aloud, so TTS can
   be cleaned independently. History/display cannot be split from each other by
   built-in hooks. [Design note: if overlay-full + history-translation-only is
   required, options are (a) accept enriched text in history too, or (b) a custom
   `myprocess.py` that appends the full text elsewhere while returning the stripped
   line — non-trivial, user-maintained Python.]

## 5. Prompt control (chatgpt-3rd-party)

Fully user-editable in the UI:

- **System prompt**: switch `使用自定义promt` + multiline `自定义promt`
  (translatorsetting.json:409-410). Default when disabled/empty
  (`translator/basetranslator.py:230-236`, `_gptlike_createsys`):

  > `You are a translator. Please help me translate the following {srclang} text into {tgtlang}. You should only tell me the translation result without any additional explanations.`

  `{srclang}`/`{tgtlang}` are replaced with English language names if the template
  is pure ASCII, else with UI-language names (`myutils/commonbase.py:226-234`).
  The system message is always `messages[0]` (gptcommon.py:424).
- **User message template**: switch `use_user_user_prompt` + multiline
  `user_user_prompt` (translatorsetting.json:421-422). Default
  (`basetranslator.py:220-228`):

  > `{DictWithPrompt[When translating, please ensure to translate the specified nouns into the translations I have designated: ]}\n{sentence}`

  `{sentence}` is mandatory (auto-appended if missing, basetranslator.py:226-227);
  `{DictWithPrompt[…]}` injects matched glossary entries and is *removed entirely
  when no entries match* (gptcommon.py:376-406);
  `{contextOriginal[N]}` / `{contextTranslation[N]}` / `{contextBoth[N]}` splice in
  N prior source/translation pairs (gptcommon.py:355-374). Docs:
  `docs/zh/guochandamoxing.md` "自定义 system prompt / 自定义 user message / prefill".
- **Prefill**: optional assistant message appended after the user message
  (`prefill_use`/`prefill`, gptcommon.py:444-446).
- **Context**: `附带上下文个数` (default **0**) replays that many prior user/assistant
  pairs (gptcommon.py:425-443; history stored at gptcommon.py:344-347). Note: the
  *assistant* turns replayed are the model's raw previous responses — with enriched
  output and context > 0, the gloss lines would be fed back into later requests.

**Could the composite instruction (translate + select words + gloss) live in
LunaTranslator's prompt config?** Yes, mechanically: enable 使用自定义promt and put
the full composite instruction in 自定义promt (or the user-message template). The
endpoint and LunaTranslator do not care what the prompt says. Tradeoffs:

- *For:* no per-request prompt logic in the proxy; user can tweak wording in the UI;
  works identically against the raw Ollama endpoint (fallback without proxy).
- *Against:* Hy-MT2 is a fine-tuned translation model whose documented usage is a
  fixed instruction template (that is why LunaTranslator's sakura backend hard-codes
  it, sakura_base.py:159-198); a long composite system prompt may degrade output
  structure/compliance vs. translating plainly and enriching deterministically in
  the proxy. Every LunaTranslator user/machine must replicate the prompt config
  (it lives in the app's user config, not versioned with our repo). The model would
  also have to emit readings/glosses in one shot in a strict line format; any
  format drift breaks downstream parsing, whereas a proxy-side two-step (translate
  via Hy-MT2, annotate via a deterministic glosser) is robust and testable.
  [INFERENCE on model behavior; the config mechanics above are cited facts.]

---

## Implications for the proxy

**Endpoints to implement (mandatory):**

1. `POST /v1/chat/completions` — the only call LunaTranslator makes
   (utils.py:953-967; no `/v1/responses` anywhere).
   - Accept both shapes: `stream: true` present → respond
     `Content-Type: text/event-stream` with standard
     `data: {"choices":[{"delta":{"content": …}}]}` chunks and a terminating
     `data: [DONE]`; `stream` absent → single JSON
     `{"choices":[{"message":{"content": …}}], "model": …}`. **Match the requested
     mode exactly** — cross-mode responses fail silently (stream req) or loudly
     (non-stream req) (Q2).
   - Chunk schema needs only `choices[0].delta.content` (+ a final chunk with
     `finish_reason`); `choices` must be a non-empty list in content chunks
     (gptcommon.py:58-62). `usage` is never read.
   - Tolerate and ignore unknown body params: at minimum `temperature`,
     `max_tokens`/`max_completion_tokens`, `top_p`, and possibly
     `frequency_penalty`, `repetition_penalty`, `reasoning_effort`,
     `thinking: {"type": …}`, plus arbitrary keys from 其他参数 (utils.py:1046-1080).
     Never 400 on extras.
   - `Authorization: Bearer …` may or may not be present (gptcommon.py:256-260);
     accept any key.
2. `GET /v1/models` returning `{"data":[{"id": "hy-mt2-7b-q8", …}]}` — optional but
   recommended so the UI's model-refresh works; on 404 LunaTranslator shows an
   explanatory error and the user must type the model manually (utils.py:1020-1050).

**Streaming verdict:** SSE streaming is ON by default and the current Ollama setup
works that way; the proxy MUST implement SSE. Non-streaming mode must also work
(one toggle away in the UI). Cross-mode answers are never tolerated.

**Text-format constraints:**

- Return **plain text** in `content`; `\n` renders as line breaks in overlay and
  history (`white-space: pre-wrap`, `innerText`). The proposed
  `译文\n見落とす（みおとす）：忽略…` format will display exactly as intended.
- Do NOT return markdown/HTML unless targeting the (default-off) markdown2html
  option; markup otherwise shows verbatim.
- Keep total output within `max_tokens` (default 1024) — enriched output is longer
  than a plain translation, so the proxy may want to request/generate with a higher
  internal budget and should not itself truncate mid-structure. [INFERENCE:
  1024 tokens is ample for sentence + a few gloss lines.]
- LunaTranslator-side filtering exists if needed: 翻译结果修正 regexes can reshape the
  result, but they hit display+history+TTS together; TTS-only cleanup is available
  via `tts_repair_regex` (Q4). Prefer shipping exactly the text you want shown.

**Prompt-placement recommendation:** keep the composite instruction **in the
proxy**, not in LunaTranslator's prompt config, with the client left at (near-)
defaults. Rationale: (a) Hy-MT2 is prompt-format-sensitive and LunaTranslator
itself hard-codes its template in the sakura backend (sakura_base.py:159-198);
(b) deterministic proxy-side enrichment (translate, then annotate) is testable and
versioned in our repo instead of per-user UI config; (c) the proxy owns the output
contract (`translation line + gloss lines`), so format drift can't originate from
editable UI text. LunaTranslator's prompt fields remain a viable escape hatch for
experiments, since both prompts are fully user-editable with documented template
variables (Q5). Additionally: keep 附带上下文个数 at its default 0, otherwise
enriched assistant turns are replayed as context into later requests
(gptcommon.py:344-347, 425-443).

**Backend to use in LunaTranslator:** 大模型通用接口 (`chatgpt-3rd-party`) with
`API接口地址 = http://<mac-lan-ip>:11435/v1` (the `/v1` suffix is preserved, not
doubled — utils.py:888-894), any API key (or none), model `hy-mt2-7b-q8`. The
sakura/特定离线翻译模型 backend is a viable alternative only if the proxy also
accepts key-less requests and `repetition_penalty`, but its fixed Hy-MT2 prompt
offers no enrichment hook on the client side.
