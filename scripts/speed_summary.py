"""Summarize latency from FilingCopilot semantic-evaluation results.

Usage:
  python scripts/speed_summary.py artifacts/speed/a-results.json
  python scripts/speed_summary.py a-results.json b-results.json
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from statistics import mean


def load_rows(path: Path) -> list[dict]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        for key in ("rows", "results", "items"):
            if isinstance(data.get(key), list):
                return data[key]
    raise SystemExit(f"{path}: cannot find a row list")


def pct(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    rank = (len(ordered) - 1) * p
    lower = int(rank)
    upper = min(lower + 1, len(ordered) - 1)
    weight = rank - lower
    return ordered[lower] * (1 - weight) + ordered[upper] * weight


def section(rows: list[dict]) -> dict:
    def value(row: dict, *keys: str) -> float:
        node = row
        for key in keys:
            node = (node or {}).get(key, 0) if isinstance(node, dict) else 0
        return float(node or 0)

    latency = [value(r, "latency_ms") for r in rows]
    author = [value(r, "trace_summary", "author_ms") for r in rows]
    review = [value(r, "trace_summary", "review_ms") for r in rows]
    retry = [value(r, "trace_summary", "retry_wait_ms") for r in rows]
    tool = [value(r, "trace_summary", "tool_ms") for r in rows]
    calls = [value(r, "model_calls") for r in rows]
    tokens = [value(r, "reported_tokens") for r in rows]
    total = sum(latency) or 1.0
    return {
        "n": len(rows),
        "answered": sum(1 for r in rows if r.get("status") == "answered"),
        "p50_s": pct(latency, 0.50) / 1000,
        "p95_s": pct(latency, 0.95) / 1000,
        "author_p50_s": pct(author, 0.50) / 1000,
        "review_p50_s": pct(review, 0.50) / 1000,
        "retry_p50_s": pct(retry, 0.50) / 1000,
        "tool_p50_s": pct(tool, 0.50) / 1000,
        "review_share": sum(review) / total,
        "author_share": sum(author) / total,
        "retry_share": sum(retry) / total,
        "calls_mean": mean(calls) if calls else 0,
        "tokens_mean": mean(tokens) if tokens else 0,
        "unsupported": sum(int(r.get("unsupported_claims") or 0) for r in rows),
        "numeric_errors": sum(int(r.get("numeric_errors") or 0) for r in rows),
        "timeouts": sum(1 for r in rows if r.get("budget_timeout")),
    }


def show(name: str, s: dict) -> None:
    print(f"\n=== {name} ===")
    print(f"rows={s['n']} answered={s['answered']}")
    print(f"P50={s['p50_s']:.1f}s  P95={s['p95_s']:.1f}s")
    print(f"author P50={s['author_p50_s']:.1f}s  review P50={s['review_p50_s']:.1f}s  retry P50={s['retry_p50_s']:.1f}s  tool P50={s['tool_p50_s']:.1f}s")
    print(f"share: review={s['review_share']:.0%}  author={s['author_share']:.0%}  retry={s['retry_share']:.0%}")
    print(f"model_calls mean={s['calls_mean']:.1f}  tokens mean={s['tokens_mean']:.0f}")
    print(f"unsupported={s['unsupported']}  numeric_errors={s['numeric_errors']}  timeouts={s['timeouts']}")


def top_slow(rows: list[dict], limit: int = 10) -> None:
    ordered = sorted(rows, key=lambda r: float(r.get("latency_ms") or 0), reverse=True)[:limit]
    print(f"\n=== slowest {len(ordered)} ===")
    for row in ordered:
        trace = row.get("trace_summary") or {}
        print(
            f"{row.get('id'):<32} {float(row.get('latency_ms') or 0)/1000:7.1f}s "
            f"author={float(trace.get('author_ms') or 0)/1000:6.1f}s "
            f"review={float(trace.get('review_ms') or 0)/1000:6.1f}s "
            f"retry={float(trace.get('retry_wait_ms') or 0)/1000:5.1f}s "
            f"calls={row.get('model_calls')} tokens={row.get('reported_tokens')}"
        )


def main() -> None:
    paths = [Path(arg) for arg in sys.argv[1:]]
    if not paths:
        raise SystemExit(__doc__)
    summaries = []
    for path in paths:
        rows = load_rows(path)
        s = section(rows)
        show(path.name, s)
        top_slow(rows)
        summaries.append((path.name, s))
    if len(summaries) == 2:
        (a_name, a), (b_name, b) = summaries
        print(f"\n=== delta: {b_name} vs {a_name} ===")
        print(f"P50 {a['p50_s']:.1f}s -> {b['p50_s']:.1f}s ({b['p50_s']-a['p50_s']:+.1f}s)")
        print(f"P95 {a['p95_s']:.1f}s -> {b['p95_s']:.1f}s ({b['p95_s']-a['p95_s']:+.1f}s)")
        print(f"review share {a['review_share']:.0%} -> {b['review_share']:.0%}")
        print(f"answered {a['answered']}/{a['n']} -> {b['answered']}/{b['n']}")
        print(f"unsupported {a['unsupported']} -> {b['unsupported']}")


if __name__ == "__main__":
    main()
