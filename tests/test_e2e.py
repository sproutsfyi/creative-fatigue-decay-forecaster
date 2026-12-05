"""Optional end-to-end test against a running server.

    FORECAST_E2E_URL=http://127.0.0.1:8080 FORECAST_E2E_KEY=sk_live_... pytest tests/test_e2e.py
"""
import json
import os
import urllib.request

import pytest

import sanitize
from test_sanitizer import FIXTURE

URL = os.getenv("FORECAST_E2E_URL")
KEY = os.getenv("FORECAST_E2E_KEY")
pytestmark = pytest.mark.skipif(not (URL and KEY), reason="set FORECAST_E2E_URL and FORECAST_E2E_KEY")


def rpc(method, params, id_):
    body = json.dumps({"jsonrpc": "2.0", "id": id_, "method": method, "params": params}).encode()
    req = urllib.request.Request(
        URL.rstrip("/") + "/mcp", data=body, method="POST",
        headers={"Content-Type": "application/json", "Accept": "application/json, text/event-stream",
                 "Authorization": f"Bearer {KEY}"},
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read())


def test_forecast_round_trip():
    rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                       "clientInfo": {"name": "e2e", "version": "1"}}, 1)
    payload, _ = sanitize.build_payload(FIXTURE, 30)
    res = rpc("tools/call", {"name": "forecast_creative_decay", "arguments": {"request": payload}}, 2)["result"]
    assert not res.get("isError"), res
    data = res.get("structuredContent") or json.loads(res["content"][0]["text"])
    assert data["creatives_analyzed"] == 5
    assert set(data["summary"]) == {"Hook Fatigue", "Body Fatigue", "Auction CPM Inflation", "Healthy Scaling"}
