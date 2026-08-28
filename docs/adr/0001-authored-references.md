# Benchmark references are authored by the agent, not recovered or crowd-sourced

The 2026-08-27 live-play log recorded source lines, selection decisions and latency but **not the rendered output**, so the translations that prompted this effort are unrecoverable; no external ja→zh reference exists for HSR dialogue either. We therefore manufacture ground truth: the agent drafts a reference translation and sparse expected picks per line, the user reviews in batches of ~25, and we iterate until both agree.

The consequence is worth stating plainly: **the benchmark's ceiling is the authoring agent's judgment.** It can prove that the pipeline stopped doing things we agreed were wrong — name fragments, function-word bullets, tautological glosses, homograph misfires — and it cannot prove the translation is good in any absolute sense. That trade is acceptable because every complaint driving this work is a gross, checkable defect rather than a question of nuance.

Considered and rejected: regression-diffing against a frozen baseline with no references (catches regressions, never tells you whether today is good), and per-line assertions with no reference translation (cheap, but leaves the translation axis unmeasured entirely). Both remain in the design as *supporting* mechanisms — the baseline run and the frozen-assertion gate — but neither can serve as the ground truth.

Reversing this is expensive: once ~100 references are reviewed, re-deriving them under a different scheme means redoing the review, which is the scarce resource in this loop.
