# HSR term table

[`terms`](terms) is the canonical, reviewable table used by both runtime
layers. Each row gives the Japanese source form, its reading, fixed zh-CN
rendering, and whether it is a pure name/setting to suppress from annotation
bullets or an ordinary word that stays eligible for a short plain gloss.

The official-source minimum (三月七, 星穹列车, 仙舟, 丹恒, 奇物) comes from
[the glossary source pass](../../docs/research/hsr-glossary-official-zh.md).
The remaining user-verified rows are the HSR terms recorded in `CONTEXT.md`.

Build the Sudachi user dictionary after changing the table:

```sh
.venv/bin/python scripts/build-game-dict.py
```

Commit the resulting `terms.dic` with the table change. The Annotation proxy
loads that dictionary on startup, so it fails early if the generated artifact
is missing.
