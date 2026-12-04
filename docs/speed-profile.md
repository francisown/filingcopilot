# Interactive latency profile

The default configuration is tuned for batch evaluation, not for a person
waiting on one answer. The interactive profile uses
`deepseek-v4.1-flash` research and `glm-5.3-flash` review. On the full
140-question set it reached **98/100 answerable coverage** with a model-backed
**P50 45.6 s / P95 90.6 s**.

## Why the default is slow

1. `FC_MIN_MODEL_INTERVAL=21` inserts a 21-second wait before each request to
   the same model. A multi-call author path pays that delay before any useful
   work.
2. `FC_REVIEW_TIMEOUT=300` (with two attempts) lets one stuck review consume
   the whole budget. Review is a second model call, not the author.
3. The default `ResearchJobs` pool has two workers. A batch benchmark is not a
   single-user interaction.
4. Review is 2–3 calls per answer (claim batch, coverage, repair), each with
   fixed provider latency even when the output is short.

## Recommended interactive profile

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

`glm-5.3-flash` is the recommended reviewer. In the 21-question stratified
check it answered every answerable row with zero unsupported claims; it is
faster and more complete than the larger `glm-5.3`, which frequently returned
partial causality and risk answers. Use the flash variant for review.

`FC_REVIEW_BATCH_SIZE=8` merges a 6-claim answer into one review call instead
of 4+2. It does not remove the separate coverage review.

`FC_MAX_ROUNDS=8` / `FC_MAX_TOOL_CALLS=20` are the quality boundary. Lowering
them caused a risk question to miss a requested regulatory category. Recover
time elsewhere.

Do not lower `FC_REASONING_EFFORT`: weaker drafts trigger more repair and
review cycles and end up slower. Leave it empty for this model.

## Full 140-question run

Configuration: interval 0, model timeout 60 s, review 60 s / one attempt,
reviewer `glm-5.3-flash`, batch 8, research 300 s, refresh 180 s, rounds 8,
tools 20, one worker. One worker is deliberate: the runner produced SQLite
`readonly database` rows with two workers on one corpus.

| Metric | Result |
|---|---:|
| Answerable rows answered | **98 / 100** |
| Expected refusals | **20 / 20** |
| Policy cases (market outage) | **20 / 20** |
| Unsupported claims | **0** |
| Numeric errors | **0** |
| Delivered rows with citation support | **100%** |
| Model-backed P50 / P95 | **45.6 s / 90.6 s** |
| Overall P50 / P95 | 0.04 s / 82.3 s |
| Total tokens | 4.28 M |
| Hard failures / evidence gaps / expected cases | **0 / 2 / 40** |

`causality-003` and `causality-019` are the two evidence gaps. Both carry
explicit limitations and delivered no unsupported claim.

If answer coverage matters more than tail latency, use the batch profile:
`FC_REVIEW_TIMEOUT=300` and `FC_REVIEW_ATTEMPTS=2`. If the provider returns 429
at interval 0, use 1–2 seconds; do not restore 21.

## Timeout and cost budget

- `FC_RESEARCH_TIMEOUT=300` is the cooperative per-question ceiling. It keeps a
  single answer from running for an hour; it is not a model-generation limit.
- `FC_REVIEW_TIMEOUT=60` is interactive. A review that cannot finish within the
  window withholds its claims instead of approving them.
- `FC_MODEL_TIMEOUT=60` is deliberate. A 30-second limit produced transient
  `APITimeoutError` rows on long prompts; the extra wait is cheaper than losing
  a verified answer.
- `FC_REFRESH_TIMEOUT=180` covers SEC acquisition. A short refresh timeout can
  turn a filing download into a false refusal.
- Mean prompt / completion usage in the current run is 33,350 / 2,322 tokens.
  Dollar cost is reported only when both per-million prices are configured;
  without prices the app reports tokens and does not invent a cost.

## Rejected changes

- **Larger `glm-5.3` reviewer.** It was slower and returned more partial
  causality/risk answers than `glm-5.3-flash`. Use the flash variant.
- **Lower reasoning effort (`low` / `medium`).** It weakened first drafts and
  triggered extra repair/review cycles, making the end-to-end result slower.
- **Compact review schema.** Shortening the per-claim descriptions lost an
  answerable row and increased token use; the reviewer relies on the detailed
  scope/absence wording.

## Operational notes

- Prefetch missing annual filings before a long run. A short refresh timeout
  can turn an SEC download into a false refusal; 180 seconds is the tested
  value.
- `FC_MIN_MODEL_INTERVAL=0` is safe on the tested OpenCode Go plan but is a
  rate-limit trade-off. If the provider returns 429, use 1–2 seconds.
- `FC_REVIEW_TIMEOUT=60` may withhold a claim that would have passed at 300 s.
  Use 300 for batch evaluation; use 60 only for an interactive profile.
- Setting `FC_REASONING_EFFORT` adds `reasoning_effort` to the request body.
  Providers that reject the field fall back once and continue.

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
