#!/usr/bin/env python3
"""Live webhook integration smoke tests for the Autonomous AI Research Agent.

Usage:
    RESEARCH_WEBHOOK_URL=http://localhost:5678/webhook/research-engine \
    RESEARCH_API_KEY=your-secret-key \
    python3 scripts/smoke_test.py
"""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request

WEBHOOK_URL = os.environ.get("RESEARCH_WEBHOOK_URL", "http://localhost:5678/webhook/research-engine")
API_KEY = os.environ.get("RESEARCH_API_KEY", "")


def post_json(payload: dict, api_key: str | None = None, timeout: int = 90) -> tuple[int, dict]:
    headers = {"Content-Type": "application/json"}
    if api_key is not None:
        headers["x-api-key"] = api_key
    req = urllib.request.Request(
        WEBHOOK_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read().decode("utf-8")
            return resp.status, json.loads(body) if body else {}
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8")
        try:
            parsed = json.loads(body) if body else {}
        except json.JSONDecodeError:
            parsed = {"raw": body}
        return exc.code, parsed


def assert_true(cond: bool, msg: str) -> None:
    if not cond:
        raise AssertionError(msg)


def main() -> int:
    if not API_KEY:
        print("ERROR: Set RESEARCH_API_KEY environment variable before running smoke tests.")
        return 2

    print(f"Running smoke tests against {WEBHOOK_URL}\n")

    # 1. Missing API key -> 401/403
    code, body = post_json({"topic": "Agentic AI"}, api_key=None)
    assert_true(code in (401, 403), f"Expected 401/403 without API key, got {code}: {body}")
    print(f"[PASS] Unauthenticated request rejected with HTTP {code}")

    # 2. Invalid payload (empty topic & bad difficulty) -> 400
    code, body = post_json({"topic": "", "difficulty": "Expert"}, api_key=API_KEY)
    assert_true(code == 400, f"Expected 400 for invalid payload, got {code}: {body}")
    assert_true(body.get("status") == "validation_error", f"Unexpected body: {body}")
    assert_true(isinstance(body.get("errors"), list) and len(body["errors"]) >= 2, f"Expected >=2 errors: {body}")
    print(f"[PASS] Invalid payload rejected with HTTP 400 ({len(body['errors'])} validation errors)")

    # 3. Valid request (Beginner difficulty — verifies Switch fix!) -> 202 + approval_url
    payload = {
        "topic": "Retrieval Augmented Generation",
        "difficulty": "Beginner",
        "requested_by": "smoke-test",
    }
    code, body = post_json(payload, api_key=API_KEY)
    assert_true(code == 202, f"Expected 202 for valid request, got {code}: {body}")
    for key in ("status", "request_id", "doc_id", "approval_url", "topic", "difficulty", "report"):
        assert_true(key in body and body[key], f"Missing or empty key '{key}' in response: {body}")
    assert_true(body["status"] == "pending_approval", f"Unexpected status: {body['status']}")
    assert_true(body["difficulty"] == "Beginner", f"Unexpected difficulty: {body['difficulty']}")
    print(f"[PASS] Valid Beginner request returned HTTP 202 with doc_id={body['doc_id']}")
    print(f"       approval_url present: {bool(body['approval_url'])}")

    print("\nAll smoke tests passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
