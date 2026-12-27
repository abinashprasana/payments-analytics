"""Public Streamable-HTTP transport for the same read-only tools.

Stateless JSON mode (no sessions to lose when the free instance sleeps), a Host
allow-list against DNS rebinding, a small request-body cap, and a per-client
token bucket. Audit lines go to stdout, which the host's log stream keeps.
"""

from __future__ import annotations

import ipaddress
import math
import os
import time
from collections import OrderedDict

import uvicorn
from mcp.server.transport_security import TransportSecuritySettings
from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse, RedirectResponse, Response

from settlement_gap_mcp import audit
from settlement_gap_mcp.server import engine, mcp

MAX_BODY_BYTES = 16 * 1024
RATE_PER_MINUTE = int(os.getenv("SETTLEMENT_GAP_RATE_PER_MINUTE", "30"))


def allowed_hosts() -> list[str]:
    hosts = ["127.0.0.1:*", "localhost:*", "127.0.0.1", "localhost"]
    public = os.getenv("RENDER_EXTERNAL_HOSTNAME") or os.getenv("SETTLEMENT_GAP_PUBLIC_HOST")
    if public:
        hosts.append(public)
    return hosts


@mcp.custom_route("/healthz", methods=["GET"])
async def healthz(_: Request) -> JSONResponse:
    meta = engine().build_metadata
    return JSONResponse({"status": "ok", "dataset_version": meta["dataset_version"], "as_of_date": meta["as_of_date"]})


HOME = """<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>The Settlement Gap: MCP server</title>
<style>body{{margin:0 auto;max-width:42rem;padding:4rem 1.5rem;background:#14161d;color:#ecede9;font:1.1rem/1.6 system-ui,sans-serif}}
a{{color:inherit}}code{{color:#cfa06a;overflow-wrap:anywhere}}</style>
<h1>The Settlement Gap</h1>
<p>This is a read-only MCP server. It's made for Claude and other AI apps, so there isn't much to see in a browser. It's running now.</p>
<p>To use it, add <code>{endpoint}</code> as a custom connector in Claude, then ask <em>why was payment 562175 flagged?</em></p>
<p>It can only run a fixed list of queries over generated data ({dataset}). It never accepts SQL.</p>
<p><a href="https://abinashprasana.github.io/payments-analytics/">Read the investigation</a> or
<a href="https://github.com/abinashprasana/payments-analytics">see the code</a>.</p></html>
"""


@mcp.custom_route("/", methods=["GET"])
async def home(_: Request) -> HTMLResponse:
    """What a person sees if they open the address instead of connecting to it."""
    public = os.getenv("RENDER_EXTERNAL_HOSTNAME") or os.getenv("SETTLEMENT_GAP_PUBLIC_HOST")
    endpoint = f"https://{public}/mcp" if public else f"http://127.0.0.1:{os.getenv('PORT', '8000')}/mcp"
    return HTMLResponse(
        HOME.format(endpoint=endpoint, dataset=engine().build_metadata["dataset_version"]),
        headers={"Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'"},
    )


def client_id(scope) -> str:
    """The caller's address, as reported by something the caller cannot forge.

    Render puts Cloudflare in front of every service. Cloudflare sets
    CF-Connecting-IP itself and rejects requests that arrive with one. The last
    X-Forwarded-For entry there is Render's own proxy, so keying on it would put
    every caller in one bucket. Anywhere else, headers are the caller's to write
    and only the socket address counts.
    """
    address = (scope.get("client") or ("unknown",))[0]
    if os.getenv("RENDER"):
        for name, value in scope.get("headers", []):
            if name == b"cf-connecting-ip":
                address = value.decode("latin-1").strip()
    try:
        parsed = ipaddress.ip_address(address)
    except ValueError:
        return address
    if parsed.version == 6 and parsed.ipv4_mapped is None:
        # One IPv6 customer usually holds a whole /64 and can rotate through it.
        return str(ipaddress.ip_network((parsed, 64), strict=False))
    return address


class RateLimit:
    """Token bucket per client: RATE_PER_MINUTE requests, refilled continuously."""

    MAX_CLIENTS = 10_000

    def __init__(self, app, per_minute: int = RATE_PER_MINUTE) -> None:
        self.app = app
        self.capacity = float(per_minute)
        self.refill = per_minute / 60.0
        # Least recently seen first. A full table drops only idle clients, so a
        # flood of new addresses cannot reset the limit of a client still calling.
        self.buckets: OrderedDict[str, tuple[float, float]] = OrderedDict()

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        tokens, last = self.buckets.pop(key, (self.capacity, now))
        tokens = min(self.capacity, tokens + (now - last) * self.refill)
        allowed = tokens >= 1
        self.buckets[key] = (tokens - 1 if allowed else tokens, now)
        if len(self.buckets) > self.MAX_CLIENTS:
            self.buckets.popitem(last=False)
        return allowed

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] != "http" or scope["path"] == "/healthz":
            await self.app(scope, receive, send)
            return
        key = client_id(scope)
        if not self.allow(key):
            # One token is back after this long, so a client knows when to retry.
            wait = max(1, math.ceil(1 / self.refill))
            await JSONResponse(
                {"jsonrpc": "2.0", "id": None, "error": {"code": -32000, "message": f"Rate limit exceeded. Try again in {wait} seconds."}},
                status_code=429,
                headers={"Retry-After": str(wait)},
            )(scope, receive, send)
            return
        if scope["method"] == "GET" and scope["path"] == "/mcp":
            accept = next((value for name, value in scope["headers"] if name == b"accept"), b"")
            if b"text/html" in accept:  # A browser. MCP clients never ask for HTML.
                reply = RedirectResponse("/", status_code=303)
            else:
                # Older clients may ask for a stream of server messages. There are
                # none, and an open stream would hold a connection for nothing.
                reply = Response(status_code=405, headers={"Allow": "POST"})
            await reply(scope, receive, send)
            return
        token = audit.client.set(audit.client_hash(key))
        try:
            await self.app(scope, receive, send)
        finally:
            audit.client.reset(token)


def create_app(per_minute: int = RATE_PER_MINUTE):
    app = mcp.streamable_http_app(
        stateless_http=True,
        json_response=True,
        max_request_body_size=MAX_BODY_BYTES,
        transport_security=TransportSecuritySettings(
            enable_dns_rebinding_protection=True,
            allowed_hosts=allowed_hosts(),
            allowed_origins=["https://claude.ai", "http://127.0.0.1:*", "http://localhost:*"],
        ),
    )
    return RateLimit(app, per_minute)


def main() -> None:
    os.environ.setdefault("SETTLEMENT_GAP_AUDIT_SINK", "stdout")
    engine()  # build the snapshot before accepting traffic
    # Hosted, the platform's proxy has to reach it. On a laptop, only the laptop should.
    host = "0.0.0.0" if os.getenv("RENDER") else "127.0.0.1"
    uvicorn.run(create_app(), host=host, port=int(os.getenv("PORT", "8000")), proxy_headers=False)


if __name__ == "__main__":
    main()
