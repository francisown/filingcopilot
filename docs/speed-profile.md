# Interactive latency profile

The default configuration is tuned for batch evaluation, not for a person
waiting on one answer. On OpenCode Go (`deepseek-v4.1-flash` research,
`glm-5.3-flash` review) the 140-question set ran at **98/100 answerable rows**
with a model-backed **P50 45.6 s / P95 90.6 s**, versus the published
**121.3 s / 464.6 s** baseline. A five-question smoke set moved from
**P50 70.3 s / P95 97.1 s** to **P50 28.6 s / P95 55.0 s** with configuration
only.

## Where the time goes

Measured on the frozen five-question smoke set (3 model-backed rows, 2
deterministic rows):

| Stage | Default | Fast profile | Notes |
|---|---:|---:|---|
| P50 end-to-end | 70.3 s | **28.6 s** | model-backed rows only |
| P95 end-to-end | 97.1 s | **55.0 s** | |
| Author model | 49.9 s | 13.4 s | 5 calls on the causality row |
| Independent review | 30.1 s | 31.4 s | 2 calls; provider latency dominates |
| Retrieval | ~0.1 s | ~0.1 s | not the bottleneck |
| Retry wait | 0 s | 0 s | no 429s observed at interval 0 |

The default is not slow because DeepSeek is slow. It is slow because:

1. `FC_MIN_MODEL_INTERVAL=21` inserts a 21-second wait before each request to
   the same model. A five-call author path wastes ~84 seconds before any
   useful work.
2. `FC_REVIEW_TIMEOUT=300` (with two attempts) lets one stuck review consume
   the whole budget. The review is a second model call, not the author.
3. The default `ResearchJobs` pool has two workers. The published benchmark
   used four workers and interval 0; a default local run is expected to be
   slower than the README's numbers.
4. Review is 2–3 calls per answer (claim batch, coverage, repair re-review),
   each 12–32 seconds even when it emits only 100–500 tokens.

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

`glm-5.3-flash` is the recommended reviewer for this profile. The full
140-question run with it answered **98/100** answerable rows, with **0**
unsupported claims and **0** numeric errors. Mimo remains a valid fallback
(96/100, P50 64.3 s / P95 107.5 s) but is slower.

Do not use the larger `glm-5.3` as the reviewer: on the 21-question stratified
sample it answered only 10/15 answerable rows and took P50 83.5 s / P95 131.3 s.
It is slower and less complete than the flash variant.

`FC_REASONING_EFFORT=low` / `medium` were tested and rejected: they reduced
draft quality, triggered extra repair/review cycles, and made the
five-question P50 worse (38.8 s / 51.7 s vs 28.6 s). Leave it empty for this
model.

`FC_REVIEW_BATCH_SIZE=8` merges a 6-claim answer into one review call instead
of 4+2. It does not remove the separate coverage review.

`FC_MAX_ROUNDS=8` / `FC_MAX_TOOL_CALLS=20` are the quality boundary. Lowering
them to 6/12 caused a risk question to miss the requested regulatory category
in the 21-question stratified sample. Prefer the quality settings and recover
time elsewhere.

## Latency versus quality

| Configuration | Rows | P50 | P95 | Answered | Unsupported | Notes |
|---|---:|---:|---:|---:|---:|---|
| Default | 5 | 70.3 s | 97.1 s | 5/5 | 0 | 21 s pacing, 300 s review |
| Fast, Mimo, batch 4 | 5 | **28.6 s** | **55.0 s** | 5/5 | 0 | best five-question run |
| Fast, Mimo, batch 8 | 5 | 61.4 s | 71.6 s | 5/5 | 0 | extra repair round; stochastic |
| Fast + reasoning low | 5 | 38.8 s | 81.5 s | 5/5 | 0 | more repair calls; rejected |
| Slow-tail 6 (default config) | 6 | 776.8 s | 1,144.2 s | 4/6 | 0 | published frozen baseline |
| Slow-tail 6 (fast profile) | 6 | **78.1 s** | **105.8 s** | 5/6 | 0 | one AMZN acquisition timeout |
| Full, Mimo | 140 | 64.3 s | 107.5 s | 96/100 | 0 | final Mimo comparison |
| Full, GLM-5.3-flash | 140 | **45.6 s** | **90.6 s** | **98/100** | 0 | recommended |

The five-question set is too small to compare configurations that differ by
one repair round. Treat it as a smoke test; use the 140-question set for the
population estimate.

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
| Timeouts / runner errors | 0 / 0 |

The published baseline on the same 140 questions was **121.3 s / 464.6 s**
with **98/100** answerable rows. This profile is about **2.7× faster at P50
and 5.1× faster at P95** at the same answerable coverage.

Two rows were evidence gaps: `causality-003` and `causality-019`. Both carry
explicit limitations and delivered no unsupported claim. The failure accounting
is 0 hard failures, 2 evidence gaps and 40 expected cases; expected refusals and
market-policy cases are not counted as failures.

If answer coverage matters more than tail latency, use the original
`FC_REVIEW_TIMEOUT=300` and `FC_REVIEW_ATTEMPTS=2`. That is the batch profile.
If the provider returns 429 at interval 0, use 1–2 seconds; do not restore 21.

## Rejected experiments

These were measured and reverted; do not repeat them without a new quality
study.

- **`glm-5.3` (non-flash) reviewer.** On 21 questions it answered 10/15
  answerable rows, with causality and risk questions frequently partial. P50
  83.5 s / P95 131.3 s. Use `glm-5.3-flash` instead.
- **`reasoning_effort=low` / `medium`.** Low produced 38.8 s P50 with more
  repair rounds; medium produced 51.7 s. Both were worse than the default.
  The author model needs its default thinking budget for first-draft quality.
- **Compact review schema.** Shortening the per-claim descriptions cut the
  8-claim schema from 18.6k to 8.6k characters, but the five-question run lost
  an answerable row (`risk-004` became partial) and used 242k tokens. The
  reviewer relies on the detailed scope/absence wording; reverted.

The five-question `glm-5.3-flash` run was inconclusive (29.2 s vs 28.6 s), but
the full 140-question run was a clear win. Do not choose a reviewer from five
questions.

## Operational notes

- Prefetch missing annual filings before a long run. A 20-second refresh
  timeout produced a false `wrong_refusal` on AMZN FY2023; 180 seconds fixed
  it. The runner counts an acquisition timeout as a refusal, not a speed win.
- `FC_MIN_MODEL_INTERVAL=0` is safe on the tested OpenCode Go plan but is a
  rate-limit trade-off. If the provider returns 429, use 1–2 seconds, not 21.
- `FC_REVIEW_TIMEOUT=60` may withhold a claim that would have passed at 300 s.
  Use 300 for batch evaluation; use 60 only for an interactive profile.
- Setting `FC_REASONING_EFFORT` adds `reasoning_effort` to the request body.
  Providers that reject the field fall back once and continue.

## Reproduce

```powershell
.\.venv\Scripts\python.exe scripts\run_semantic_evaluation.py `
  --gold evaluation\semantic_questions_v1.json --workers 1 `
  --results artifacts\speed\q-results.json `
  --failures artifacts\speed\q-failures.json `
  --checkpoint artifacts\speed\q-checkpoint.json `
  --output artifacts\speed\q-report.json

.\.venv\Scripts\python.exe scripts\speed_summary.py artifacts\speed\q-results.json
```
