import json
import socket
import threading
import time

import anyio
import httpx2
import pytest
import uvicorn
from mcp import Client

from settlement_gap_mcp import server
from settlement_gap_mcp.http import RateLimit, client_id, create_app


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


@pytest.fixture(scope="module")
def base_url():
    server.engine()
    port = _free_port()
    uv = uvicorn.Server(uvicorn.Config(create_app(per_minute=1000), host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=uv.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 20
    while not uv.started:
        assert time.monotonic() < deadline, "server did not start"
        time.sleep(0.05)
    yield f"http://127.0.0.1:{port}"
    uv.should_exit = True
    thread.join(timeout=5)


@pytest.fixture(autouse=True)
def audit_log(tmp_path, monkeypatch):
    path = tmp_path / "audit.jsonl"
    monkeypatch.setenv("SETTLEMENT_GAP_AUDIT_LOG", str(path))
    return path


def test_healthz(base_url):
    body = httpx2.get(base_url + "/healthz").json()
    assert body["status"] == "ok" and body["dataset_version"].startswith("settlement-gap")


def test_trace_over_http_is_audited_with_hashed_client(base_url, audit_log):
    async def go():
        async with Client(base_url + "/mcp") as client:
            return await client.call_tool("trace_payment", {"payment_id": 562175})

    result = anyio.run(go)
    assert result.structured_content["primary_reason"] == "missing"
    entry = json.loads(audit_log.read_text(encoding="utf-8").splitlines()[-1])
    assert entry["transport"] == "http" and entry["outcome"] == "allowed"
    assert entry["client"] and "127.0.0.1" not in audit_log.read_text(encoding="utf-8")


def _rpc(base_url, body, **headers):
    return httpx2.post(
        base_url + "/mcp",
        content=body,
        headers={"content-type": "application/json", "accept": "application/json, text/event-stream", **headers},
    )


def test_foreign_host_is_rejected(base_url):
    response = _rpc(base_url, b"{}", host="evil.example")
    assert response.status_code == 421


def test_foreign_origin_is_rejected(base_url):
    response = _rpc(base_url, b"{}", origin="https://evil.example")
    assert response.status_code == 403


def test_oversized_body_is_rejected(base_url):
    response = _rpc(base_url, b"{" + b" " * (32 * 1024) + b"}")
    assert response.status_code == 413


def test_rate_limit_bucket():
    limiter = RateLimit(app=None, per_minute=3)
    assert [limiter.allow("a") for _ in range(4)] == [True, True, True, False]
    assert limiter.allow("b")


def test_flood_of_new_clients_does_not_reset_an_active_one(monkeypatch):
    monkeypatch.setattr(RateLimit, "MAX_CLIENTS", 50)
    limiter = RateLimit(app=None, per_minute=3)
    for _ in range(3):
        assert limiter.allow("noisy")
    for index in range(500):
        limiter.allow(f"flood-{index}")
        if index % 20 == 0:
            assert not limiter.allow("noisy")
    assert len(limiter.buckets) <= 50


def _scope(socket_address, **headers):
    return {
        "client": (socket_address, 1234),
        "headers": [(k.replace("_", "-").encode(), v.encode()) for k, v in headers.items()],
    }


def test_client_is_read_from_cloudflare_only_on_render(monkeypatch):
    forged = _scope("10.0.0.7", x_forwarded_for="6.6.6.6, 10.0.0.7", cf_connecting_ip="81.2.69.142")
    monkeypatch.delenv("RENDER", raising=False)
    assert client_id(forged) == "10.0.0.7"
    monkeypatch.setenv("RENDER", "true")
    assert client_id(forged) == "81.2.69.142"
    # Two callers behind the same Render proxy stay apart.
    assert client_id(_scope("10.0.0.7", cf_connecting_ip="81.2.69.160")) != client_id(forged)


def test_ipv6_callers_share_their_64_bit_prefix(monkeypatch):
    monkeypatch.setenv("RENDER", "true")
    first, second, other = (
        client_id(_scope("10.0.0.7", cf_connecting_ip=address))
        for address in ("2001:db8::1", "2001:db8::ffff:2", "2001:db8:0:1::1")
    )
    assert first == second != other


def test_stdout_sink_for_hosted_mode(monkeypatch, capsys, tmp_path):
    from settlement_gap_mcp import audit

    monkeypatch.setenv("SETTLEMENT_GAP_AUDIT_SINK", "stdout")
    audit.record("list_queries", {}, outcome="allowed", row_count=9)
    out = capsys.readouterr().out
    assert out.startswith("audit ") and json.loads(out[6:])["row_count"] == 9
    assert not (tmp_path / "audit.jsonl").exists()
