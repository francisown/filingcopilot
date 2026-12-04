# Latency and cost budget

The repository ships two profiles. The **batch profile** keeps conservative
retry and review limits; the **interactive profile** is for a single person
waiting on one answer. The current measured numbers below use the interactive
profile and are the only latency figures reported for the project.

## Current interactive budget

```dotenv
FC_MIN_MODEL_INTERVAL=0
FC_MODEL_TIMEOUT=60
FC_MODEL_ATTEMPTS=2
FC_REVIEW_MODEL=glm-5.3-flash
FC_REVIEW_TIMEOUT=60
FC_REVIEW_ATTEMPTS=1
FC_REVIEW_BATCH_SIZE=8
FC_RESEARCH_TIMEOUT=300
FC_REFRESH_TIMEOUT=180
FC_MAX_ROUNDS=8
FC_MAX_TOOL_CALLS=20
FC_REASONING_EFFORT=
```

Measured on the full 140-question set:

| Metric | Result |
|---|---:|
| Model-backed questions | 60 |
| Model-backed P50 / P95 | **45.6 s / 90.6 s** |
| Overall P50 / P95 | 0.04 s / 82.3 s |
| Total tokens | 4.28 M |
| Mean prompt / completion tokens | 33,350 / 2,322 |
| Hard failures / evidence gaps / expected cases | **0 / 2 / 40** |

The overall median is low because deterministic numeric, cross-period, refusal
and market-policy rows do not call the model. Use the model-backed row for
research latency and the overall row for throughput planning.

## Where the budget goes

- **Retrieval** is milliseconds and is not the bottleneck.
- **Author turns** are the larger half of model time: tool selection, evidence
  reading and synthesis. They stay bounded by `FC_MAX_ROUNDS` and
  `FC_MAX_TOOL_CALLS`.
- **Independent review** is 2–3 calls per answer (claim batch, coverage,
  repair). The reviewer model choice matters more than the review prompt size.

The largest avoidable costs are repeated repair loops, oversized author
contexts, and running the batch timeout profile for an interactive request.
Do not lower the author's reasoning budget to buy latency: it produces weaker
drafts, which trigger more repair/review cycles.

## Timeout policy

- `FC_RESEARCH_TIMEOUT=300` is the cooperative per-question ceiling. It keeps a
  single answer from running for an hour; it is not a model-generation limit.
- `FC_REVIEW_TIMEOUT=60` is interactive. A review that cannot finish within the
  window withholds its claims instead of approving them. Use 300 seconds for a
  batch run where coverage matters more than tail latency.
- `FC_MODEL_TIMEOUT=60` is deliberate. A 30-second limit produced transient
  `APITimeoutError` rows on long prompts; the extra wait is cheaper than losing
  a verified answer.
- `FC_REFRESH_TIMEOUT=180` covers SEC acquisition. A 20-second refresh timeout
  can turn a filing download into a false refusal.

If the provider returns 429 at `FC_MIN_MODEL_INTERVAL=0`, use 1–2 seconds. Do
not restore the old blanket 21-second delay.

## Cost

Token counts are always recorded. Dollar cost is reported only when both
`FC_MODEL_INPUT_PRICE_PER_MILLION` and `FC_MODEL_OUTPUT_PRICE_PER_MILLION` are
configured; without prices the app deliberately does not invent a cost. For a
per-answer quote, use the token table above and the provider's current prices.

## Reproduce

```powershell
.\.venv\Scripts\python.exe scripts\run_semantic_evaluation.py `
  --gold evaluation\semantic_questions_v1.json --workers 1 `
  --results artifacts\speed\results.json `
  --failures artifacts\speed\failures.json `
  --checkpoint artifacts\speed\checkpoint.json `
  --output artifacts\speed\report.json

.\.venv\Scripts\python.exe scripts\speed_summary.py artifacts\speed\results.json
```
