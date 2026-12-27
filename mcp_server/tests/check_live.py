"""Check a running HTTP copy from the outside, the way a client would meet it.

Usage, from mcp_server/:  uv run python tests/check_live.py https://<address>
Makes about 20 requests, so run it once a minute at most: the limit is 30. Add
--flood to test that limit too, which locks your own address out for a minute.
"""

from __future__ import annotations

import asyncio
import json
import sys
import urllib.error
import urllib.request

from mcp import Client

base = sys.argv[1].rstrip("/").removesuffix("/mcp")
failures = 0


def check(name: str, passed: bool, detail: object = "") -> None:
    global failures
    failures += not passed
    print("PASS" if passed else "FAIL", name, detail)


def request(path: str = "/mcp", body: bytes | None = None, **headers: str) -> tuple[int, dict[str, str], str]:
    defaults = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream", "User-Agent": "settlement-gap-check"}
    call = urllib.request.Request(base + path, data=body, headers=defaults | headers)
    try:
        with urllib.request.urlopen(call, timeout=120) as reply:
            return reply.status, dict(reply.headers), reply.read().decode()
    except urllib.error.HTTPError as error:
        return error.code, dict(error.headers), error.read().decode()


def hello(version: str = "2025-11-25") -> bytes:
    client = {"protocolVersion": version, "capabilities": {}, "clientInfo": {"name": "check", "version": "1"}}
    return json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": client}).encode()


async def tools() -> None:
    async with Client(base + "/mcp") as client:
        names = sorted(tool.name for tool in (await client.list_tools()).tools)
        check("three tools", names == ["list_queries", "run_query", "trace_payment"], names)
        found = (await client.call_tool("list_queries", {})).structured_content
        check("list_queries", found["row_count"] > 0, f"{found['row_count']} queries")
        result = (await client.call_tool("run_query", {"query_id": "exception_rate_screen"})).structured_content
        check("run_query stops at 200 rows", result["row_count"] == 200, f"of {result['total_rows']}")
        trace = (await client.call_tool("trace_payment", {"payment_id": 562175})).structured_content
        check("trace_payment", trace["primary_reason"] == "missing", f"562175 is {trace['primary_reason']}")
        for name, tool, arguments in (
            ("made-up query refused", "run_query", {"query_id": "drop_tables"}),
            ("SQL refused", "run_query", {"query_id": "close_summary", "sql": "select 1"}),
            ("unknown tool refused", "execute_sql", {"sql": "select 1"}),
        ):
            try:
                refused = (await client.call_tool(tool, arguments)).is_error
            except Exception:  # the client raises for a refusal it reads as a protocol error
                refused = True
            check(name, refused)


status, _, text = request("/healthz")
check("awake", status == 200, text)
status, _, text = request("/mcp", Accept="text/html")
check("a browser gets a page", status == 200 and "read-only MCP server" in text)
asyncio.run(tools())
for version in ("2025-06-18", "2025-11-25"):
    check(f"older client, {version}", request(body=hello(version))[0] == 200)
check("foreign origin refused", request(body=hello(), Origin="https://evil.example")[0] == 403)
check("17 KB body refused", request(body=b"x" * 17_000)[0] == 413)
check("idle stream refused", request(Accept="text/event-stream")[0] == 405)
if "--flood" in sys.argv:
    replies = [request(body=hello()) for _ in range(45)]
    limited = [headers for code, headers, _ in replies if code == 429]
    retry = {name.lower(): value for name, value in limited[0].items()}.get("retry-after") if limited else None
    check("rate limit", bool(retry), f"{len(limited)} of 45 refused, retry after {retry}s")
sys.exit(1 if failures else 0)
