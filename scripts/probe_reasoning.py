"""Probe whether the author model honors reasoning-effort controls.

Run after the baseline benchmark, not concurrently with it:
  python scripts/probe_reasoning.py
"""

from __future__ import annotations

import json
import os
import time

from openai import OpenAI

from filingcopilot.settings import Settings

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_financial_fact",
            "description": "Look up one reported financial fact.",
            "parameters": {
                "type": "object",
                "properties": {
                    "ticker": {"type": "string"},
                    "metric": {"type": "string"},
                    "fiscal_year": {"type": "integer"},
                },
                "required": ["ticker", "metric", "fiscal_year"],
                "additionalProperties": False,
            },
        },
    }
]

MESSAGES = [
    {"role": "system", "content": "Use the supplied tool; do not answer from memory."},
    {"role": "user", "content": "What was Microsoft's FY2025 revenue? Use get_financial_fact."},
]


def main() -> None:
    settings = Settings.from_env()
    headers = {"User-Agent": "FilingCopilot/1.0"}
    session = os.getenv("FC_SESSION_ID", "").strip()
    if session:
        headers["x-opencode-session"] = session
    client = OpenAI(
        api_key=settings.api_key,
        base_url=settings.api_base or None,
        timeout=60,
        max_retries=0,
        default_headers=headers,
    )
    variants = [
        ("default", {}),
        ("reasoning_effort=low", {"extra_body": {"reasoning_effort": "low"}}),
        ("reasoning_effort=minimal", {"extra_body": {"reasoning_effort": "minimal"}}),
        ("thinking=disabled", {"extra_body": {"thinking": {"type": "disabled"}}}),
    ]
    for label, extra in variants:
        started = time.perf_counter()
        try:
            response = client.chat.completions.create(
                model=settings.model,
                messages=MESSAGES,
                tools=TOOLS,
                tool_choice="auto",
                max_tokens=256,
                **extra,
            )
            usage = response.usage
            details = getattr(usage, "completion_tokens_details", None)
            reasoning = getattr(details, "reasoning_tokens", None) if details else None
            calls = response.choices[0].message.tool_calls or []
            print(json.dumps({
                "variant": label,
                "ms": round((time.perf_counter() - started) * 1000),
                "finish": response.choices[0].finish_reason,
                "completion_tokens": usage.completion_tokens if usage else None,
                "reasoning_tokens": reasoning,
                "tool_calls": len(calls),
            }, ensure_ascii=False))
        except Exception as exc:
            print(json.dumps({
                "variant": label,
                "ms": round((time.perf_counter() - started) * 1000),
                "error": type(exc).__name__,
                "message": str(exc)[:240],
            }, ensure_ascii=False))


if __name__ == "__main__":
    main()
