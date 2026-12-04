# Evaluation

This page records the current 140-question evaluation and the checks behind
it. Raw run records, provider request logs and the full machine-readable result
files stay local; they are not committed.

## Current run (2026-12-03)

140 questions, `deepseek-v4.1-flash` research and `glm-5.3-flash` review, one
worker, zero model interval, 60-second review timeout, batch size 8, 60-second
model timeout, 300-second research ceiling, 180-second refresh timeout,
8 rounds / 20 tools. The full configuration is in
[Interactive speed profile](speed-profile.md).

| Metric | Result |
|---|---:|
| Answerable coverage | **98 / 100** |
| Expected refusals | **20 / 20** |
| Market-source policy cases | **20 / 20** |
| Unsupported claims / numeric errors | **0 / 0** |
| Citation support on delivered rows | **100%** |
| Model-backed P50 / P95 | **45.6 s / 90.6 s** |
| Overall P50 / P95 | 0.04 s / 82.3 s |
| Total tokens | 4.28 M |
| Failure accounting | **0 hard · 2 evidence gaps · 40 expected cases** |

`causality-003` and `causality-019` are the two evidence gaps; both returned
explicit limitations and no unsupported claim. There were no wrong refusals,
unsupported claims, numeric errors, citation failures, timeouts or runner
errors. These are engineering coverage measurements, not an independent human
accuracy study.

The failure file is a **categorized non-answered list**, not a failure count:
`failure_count` is 2 (the evidence gaps), `hard_failure_count` is 0, and
`expected_case_count` is 40 (20 expected refusals + 20 market-policy cases).
Expected cases are never counted as failures. `failure_breakdown` reports the
full classification for every row.

## What the checks prove

- Typed financial facts and calculations are checked for ticker, metric, unit,
  period and arithmetic consistency.
- Narrative claims must cite observed filing passages and pass deterministic
  scope gates plus the configured review model.
- Unsupported or unverified claims are withheld instead of being counted as
  correct.
- Designed insufficiency questions must return a specific limitation rather
  than a fabricated answer.
- A saved research package can be verified offline; package verification proves
  consistency of the saved evidence, not semantic correctness.

## Known limitations

The published full run is a model-assisted workflow measurement, not an
independent human gold standard. Causality questions can remain partial when a
filing names several drivers but does not disclose each driver's contribution
to a consolidated margin change. Negation questions remain conservative when a
selected passage cannot establish a document-wide absence. The two current
evidence gaps are causality questions with explicit limitations.

## External reference sets

These records are separate from the live workflow and use their own gold data.
The FinanceBench full-filing, FinanceBench answer-support and FinDER
answer-support records are produced locally by the evaluator and are not
committed.

For answer support, `full / partial / unsupported` is the strict classification.
The evaluable subset is the only denominator that can be interpreted as answer
support: its gold answer must be fully supported by its gold evidence. A raw
full rate also includes rows whose reference evidence cannot support the gold
answer and is therefore not a model-accuracy estimate.

## Reproduce

```powershell
python -m pip install -e ".[dev,semantic,evaluation]"
python -m pytest -q

.\.venv\Scripts\python.exe scripts\run_semantic_evaluation.py `
  --gold evaluation\semantic_questions_v1.json --workers 1 `
  --results artifacts\speed\results.json `
  --failures artifacts\speed\failures.json `
  --checkpoint artifacts\speed\checkpoint.json `
  --output artifacts\speed\report.json

.\.venv\Scripts\python.exe scripts\speed_summary.py artifacts\speed\results.json
```

The external retrieval checks are opt-in. Datasets, PDFs and model weights are
gitignored, and upstream files can change the parsed-document set:

```powershell
python scripts/fetch_financebench.py
python scripts/evaluate_financebench.py --scope company_year --chunk-strategy section `
  --chunk-size 3000 --parent-chars 4000 --top1-rerank title --rerank off `
  --output artifacts/financebench-eval.json
python scripts/evaluate_finder.py --scope company --rerank flashrank `
  --output artifacts/finder-eval.json
```

API keys, local corpora and raw run reports are excluded by `.gitignore`.
