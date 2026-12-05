#!/usr/bin/env python3
"""Outside-in smoke test for a remote MCP server (Streamable HTTP). Python 3.8+, standard library only.

Usage:
  python3 mcp_smoke_test.py https://example.com/mcp
  MCP_TOKEN=... python3 mcp_smoke_test.py https://example.com/mcp
  MCP_TOKEN=... python3 mcp_smoke_test.py https://example.com/mcp --call ask_site --args '{"question": "..."}'

Without a token it checks: 401 + WWW-Authenticate, OAuth discovery documents (if any), that a bad token is
refused, that error bodies don't expose internals, and how a foreign Origin header is treated.
With MCP_TOKEN (a personal key or an OAuth access token, read from the environment so it stays out of shell
history) it also checks: initialize, notifications/initialized -> 202, ping, tools/list (names, descriptions,
schemas, annotations, size), prompts/list, unknown method, unknown tool, malformed JSON.
--call runs ONE tool. Only call read-only tools: a write tool (e.g. feedback) would create real data.

It never prints the token. Exit code: 0 when there is no FAIL line, 1 otherwise, 2 on usage errors.
"""
import argparse
import json
import os
import re
import secrets
import sys
import urllib.error
import urllib.parse
import urllib.request

DEFAULT_PROTOCOL = "2025-11-25"
UA = "mcp-smoke-test/1.0"
COUNTS = {"PASS": 0, "WARN": 0, "FAIL": 0, "INFO": 0}

# Patterns that suggest an error body is leaking internals (stack traces, SQL, file paths).
LEAK_PATTERNS = [
    r"Traceback \(most recent call last\)", r"Fatal error", r"Stack trace", r"Warning</b>:",
    r"\bon line \d+", r"SQLSTATE", r"error in your SQL syntax", r"/var/www/", r"/home/[a-z0-9_-]+/",
    r"wp-content/", r"node_modules/", r"at [\w.$<>]+ \([^)]*\.(?:js|ts):\d+", r"Exception in thread",
]


def say(level, msg):
    COUNTS[level] += 1
    print(f"[{level}] {msg}")


class Resp:
    def __init__(self, status, headers, body):
        self.status = status
        self.headers = {k.lower(): v for k, v in (headers or {}).items()}
        self.body = body or ""

    def header(self, name):
        return self.headers.get(name.lower(), "")

    def json(self):
        """Parse a JSON body or the last JSON-RPC message of an SSE stream; None if neither."""
        ctype = self.header("content-type")
        text = self.body.strip()
        if not text:
            return None
        if "text/event-stream" in ctype:
            msgs = []
            for block in re.split(r"\r?\n\r?\n", text):
                data = "\n".join(l[5:].lstrip() for l in block.splitlines() if l.startswith("data:"))
                if data:
                    try:
                        msgs.append(json.loads(data))
                    except ValueError:
                        pass
            return msgs[-1] if msgs else None
        try:
            return json.loads(text)
        except ValueError:
            return None


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


OPENER = urllib.request.build_opener(NoRedirect)


def http(method, url, body=None, headers=None, timeout=20):
    h = {"User-Agent": UA}
    h.update(headers or {})
    data = body.encode("utf-8") if isinstance(body, str) else body
    req = urllib.request.Request(url, data=data, headers=h, method=method)
    try:
        with OPENER.open(req, timeout=timeout) as r:
            return Resp(r.status, dict(r.headers), r.read(2_000_000).decode("utf-8", "replace"))
    except urllib.error.HTTPError as e:
        try:
            raw = e.read(2_000_000).decode("utf-8", "replace")
        except Exception:
            raw = ""
        return Resp(e.code, dict(e.headers or {}), raw)
    except Exception as e:  # network errors, TLS errors, timeouts
        return Resp(0, {}, f"{type(e).__name__}: {e}")


def check_leaks(label, resp, level="FAIL"):
    hits = [p for p in LEAK_PATTERNS if re.search(p, resp.body)]
    if hits:
        say(level, f"{label}: response body looks like it exposes internals (matched: {', '.join(hits[:3])})"
                   + ("; check by hand, course material can contain such text" if level != "FAIL" else ""))
    return not hits


class Client:
    def __init__(self, url, token, protocol, timeout):
        self.url, self.token, self.protocol, self.timeout = url, token, protocol, timeout
        self.session = None
        self.negotiated = None
        self.next_id = 1

    def post(self, payload, token="__default__", extra=None):
        h = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
        tok = self.token if token == "__default__" else token
        if tok:
            h["Authorization"] = f"Bearer {tok}"
        if self.session:
            h["Mcp-Session-Id"] = self.session
        if self.negotiated:
            h["MCP-Protocol-Version"] = self.negotiated
        h.update(extra or {})
        body = payload if isinstance(payload, str) else json.dumps(payload)
        return http("POST", self.url, body, h, self.timeout)

    def rpc(self, method, params=None, **kw):
        msg = {"jsonrpc": "2.0", "id": self.next_id, "method": method}
        self.next_id += 1
        if params is not None:
            msg["params"] = params
        r = self.post(msg, **kw)
        return r, r.json()

    def init_params(self):
        return {"protocolVersion": self.protocol, "capabilities": {},
                "clientInfo": {"name": UA.split("/")[0], "version": UA.split("/")[1]}}


def fetch_json(url, timeout):
    r = http("GET", url, headers={"Accept": "application/json"}, timeout=timeout)
    return r, (r.json() if r.status == 200 else None)


def well_known_candidates(base_url, suffix):
    """RFC 8414 / RFC 9728 style: insert /.well-known/<suffix> between origin and path, then the bare form."""
    p = urllib.parse.urlsplit(base_url)
    origin = f"{p.scheme}://{p.netloc}"
    path = p.path.rstrip("/")
    out = []
    if path:
        out.append(f"{origin}/.well-known/{suffix}{path}")
    out.append(f"{origin}/.well-known/{suffix}")
    return out


def check_unauthenticated(c, args):
    print("\n== Without credentials")
    r, _ = c.rpc("initialize", c.init_params(), token=None)
    prm_url = None
    if r.status == 0:
        say("FAIL", f"cannot reach the server: {r.body}")
        return False, None
    if r.status == 401:
        say("PASS", "initialize without credentials -> 401")
        www = r.header("www-authenticate")
        if www:
            say("PASS", f"WWW-Authenticate present: {www[:160]}")
            m = re.search(r'resource_metadata="([^"]+)"', www)
            if m:
                prm_url = m.group(1)
            else:
                say("INFO", "no resource_metadata in WWW-Authenticate (fine for key-only servers; OAuth clients use it)")
        else:
            say("WARN", "401 without a WWW-Authenticate header")
    elif r.status == 200:
        say("WARN", "server answers initialize without credentials (fine only if the content is public)")
    else:
        say("WARN", f"initialize without credentials -> HTTP {r.status}")
    check_leaks("unauthenticated initialize", r)

    bad = "invalid_" + secrets.token_hex(16)
    r, _ = c.rpc("tools/list", {}, token=bad)
    if r.status == 401:
        say("PASS", "made-up token -> 401")
    elif r.status in (403, 429):
        say("PASS", f"made-up token -> {r.status}")
    elif r.status == 200:
        say("FAIL", "made-up token was accepted (HTTP 200)")
    else:
        say("WARN", f"made-up token -> HTTP {r.status}")
    check_leaks("bad-token tools/list", r)

    r = http("GET", c.url, headers={"Accept": "text/event-stream"}, timeout=c.timeout)
    say("INFO", f"GET on the endpoint -> HTTP {r.status} (405 is typical for a stateless server)")
    check_leaks("GET endpoint", r)
    return True, prm_url


def check_oauth_discovery(c, prm_url):
    print("\n== OAuth discovery")
    prm = None
    candidates = [prm_url] if prm_url else well_known_candidates(c.url, "oauth-protected-resource")
    for u in candidates:
        r, j = fetch_json(u, c.timeout)
        if isinstance(j, dict):
            prm, prm_url = j, u
            break
    if not prm:
        say("INFO", "no protected-resource metadata found: only key-based clients (Claude Code, Cursor) can connect; "
                    "claude.ai and ChatGPT connectors need OAuth")
        return
    say("PASS", f"protected-resource metadata at {prm_url}")
    res = str(prm.get("resource", ""))
    if res.rstrip("/") == c.url.rstrip("/"):
        say("PASS", "resource equals the MCP URL")
    else:
        say("WARN", f"resource is '{res}', not the MCP URL; clients bind tokens to this value")
    servers = prm.get("authorization_servers") or []
    if not servers:
        say("FAIL", "authorization_servers is empty")
        return
    issuer = str(servers[0])
    asm = None
    for u in well_known_candidates(issuer, "oauth-authorization-server") + well_known_candidates(issuer, "openid-configuration"):
        r, j = fetch_json(u, c.timeout)
        if isinstance(j, dict) and j.get("issuer"):
            asm = j
            say("PASS", f"authorization server metadata at {u}")
            break
    if not asm:
        say("FAIL", f"no authorization server metadata found for issuer {issuer}")
        return
    if str(asm.get("issuer", "")).rstrip("/") != issuer.rstrip("/"):
        say("WARN", f"metadata issuer '{asm.get('issuer')}' differs from '{issuer}'")
    for key in ("authorization_endpoint", "token_endpoint"):
        v = str(asm.get(key, ""))
        if v.startswith("https://"):
            say("PASS", f"{key}: {v}")
        else:
            say("FAIL", f"{key} missing or not https: '{v}'")
    if "S256" in (asm.get("code_challenge_methods_supported") or []):
        say("PASS", "PKCE S256 supported")
    else:
        say("FAIL", "code_challenge_methods_supported lacks S256 (MCP clients require PKCE S256)")
    if "plain" in (asm.get("code_challenge_methods_supported") or []):
        say("WARN", "PKCE 'plain' is advertised; allow S256 only")
    if "code" not in (asm.get("response_types_supported") or []):
        say("FAIL", "response_types_supported lacks 'code'")
    grants = asm.get("grant_types_supported") or []
    if grants and "refresh_token" not in grants:
        say("WARN", "no refresh_token grant: members will have to sign in again every time the access token expires")
    cimd = asm.get("client_id_metadata_document_supported") is True
    dcr = bool(asm.get("registration_endpoint"))
    if cimd:
        say("PASS", "Client ID Metadata Documents supported")
    if dcr:
        say("INFO", "Dynamic Client Registration endpoint advertised: make sure it is rate-limited and validated")
    if not cimd and not dcr:
        say("WARN", "neither client_id_metadata_document_supported nor registration_endpoint: AI apps cannot identify themselves")
    if asm.get("revocation_endpoint"):
        say("PASS", "revocation endpoint advertised")
    else:
        say("INFO", "no revocation_endpoint advertised")


def check_origin(c):
    print("\n== Origin handling")
    r, _ = c.rpc("initialize", c.init_params(), extra={"Origin": "https://evil.example"})
    acao = r.header("access-control-allow-origin")
    acac = r.header("access-control-allow-credentials").lower() == "true"
    if acao == "https://evil.example" or (acao == "*" and acac):
        if r.status == 200:
            say("FAIL", f"foreign Origin is served AND reflected in CORS headers (Allow-Origin: {acao}, credentials: {acac})")
        else:
            say("WARN", f"foreign Origin is reflected in CORS headers (Allow-Origin: {acao}, credentials: {acac}) although "
                        f"the request was refused (HTTP {r.status}); low risk if the endpoint never accepts cookies "
                        "(WordPress REST does this on every route by default)")
    if r.status == 403:
        say("PASS", "foreign Origin -> 403")
    elif r.status == 200 and c.token:
        say("WARN", "a request with a foreign Origin header was served; the spec asks servers to validate Origin (403)")
    else:
        say("INFO", f"foreign Origin -> HTTP {r.status}")


def check_authenticated(c, args):
    print("\n== With MCP_TOKEN")
    r, j = c.rpc("initialize", c.init_params())
    if r.status != 200 or not isinstance(j, dict) or "result" not in j:
        say("FAIL", f"initialize with token failed: HTTP {r.status} {r.body[:200]}")
        check_leaks("initialize", r)
        return
    res = j["result"]
    c.session = r.header("mcp-session-id") or None
    c.negotiated = res.get("protocolVersion")
    say("PASS", f"initialize OK, protocolVersion {c.negotiated}, server {res.get('serverInfo', {}).get('name')} "
                f"{res.get('serverInfo', {}).get('version', '')}")
    if c.negotiated != c.protocol:
        say("INFO", f"server answered {c.negotiated} to a request for {c.protocol}")
    if c.session:
        say("INFO", "server issued an Mcp-Session-Id (stateful); sending it on later requests")
    caps = res.get("capabilities") or {}
    if "tools" not in caps:
        say("FAIL", "capabilities.tools missing")
    instr = res.get("instructions") or ""
    if instr:
        say("PASS", f"server instructions present ({len(instr)} chars)")
    else:
        say("WARN", "no server instructions: they tell the AI to cite sources, respect privacy, etc.")

    r = c.post({"jsonrpc": "2.0", "method": "notifications/initialized"})
    if r.status == 202:
        say("PASS", "notifications/initialized -> 202")
    else:
        say("WARN", f"notifications/initialized -> HTTP {r.status} (spec: 202 Accepted, empty body)")

    r, j = c.rpc("ping")
    if isinstance(j, dict) and j.get("result") == {}:
        say("PASS", "ping -> {}")
    else:
        say("WARN", f"ping returned {r.status} {r.body[:120]}")

    tools, cursor, pages, raw_size = [], None, 0, 0
    while pages < 5:
        r, j = c.rpc("tools/list", {"cursor": cursor} if cursor else {})
        pages += 1
        raw_size += len(r.body)
        if not isinstance(j, dict) or "result" not in j:
            say("FAIL", f"tools/list failed: HTTP {r.status} {r.body[:200]}")
            return
        tools += j["result"].get("tools", [])
        cursor = j["result"].get("nextCursor")
        if not cursor:
            break
    say("PASS" if tools else "FAIL", f"tools/list: {len(tools)} tools")
    writers = []
    for t in tools:
        name = str(t.get("name", ""))
        if not re.fullmatch(r"[A-Za-z0-9_.-]{1,64}", name):
            say("FAIL", f"tool name '{name}' is not 1-64 chars of [A-Za-z0-9_.-]")
        if len(str(t.get("description", ""))) < 40:
            say("WARN", f"{name}: description under 40 chars; say WHEN the AI should use it")
        schema = t.get("inputSchema")
        if not isinstance(schema, dict) or schema.get("type") != "object":
            say("FAIL", f"{name}: inputSchema missing or not type=object")
        if not (t.get("annotations") or {}).get("readOnlyHint"):
            writers.append(name)
    if writers:
        say("INFO", f"not marked readOnlyHint: {', '.join(writers)}")
    if len(writers) > 1:
        say("WARN", "more than one tool is not read-only; a learning-site connector should have at most one write tool (feedback)")
    if raw_size > 40_000:
        say("WARN", f"tools/list is {raw_size // 1000} KB; every conversation pays for it, so trim descriptions")
    else:
        say("PASS", f"tools/list size {raw_size // 1000 or '<1'} KB")

    if "prompts" in caps:
        r, j = c.rpc("prompts/list", {})
        names = [p.get("name") for p in (j or {}).get("result", {}).get("prompts", [])] if isinstance(j, dict) else []
        say("PASS" if names else "WARN", f"prompts/list: {', '.join(map(str, names)) or 'none'}")

    r, j = c.rpc("no/such_method", {})
    code = (j or {}).get("error", {}).get("code") if isinstance(j, dict) else None
    if code == -32601:
        say("PASS", "unknown method -> -32601")
    else:
        say("WARN", f"unknown method -> HTTP {r.status}, error code {code} (expected -32601)")
    check_leaks("unknown method", r)

    r, j = c.rpc("tools/call", {"name": "no_such_tool_" + secrets.token_hex(3), "arguments": {}})
    is_err = isinstance(j, dict) and ("error" in j or (j.get("result") or {}).get("isError"))
    say("PASS" if is_err else "WARN", f"unknown tool -> {'error' if is_err else 'no error'} (HTTP {r.status})")
    check_leaks("unknown tool", r)

    r = c.post('{"jsonrpc": "2.0", "id": 99, "method": ')
    code = (r.json() or {}).get("error", {}).get("code") if isinstance(r.json(), dict) else None
    if r.status == 400 or code == -32700:
        say("PASS", f"malformed JSON -> HTTP {r.status}, code {code}")
    else:
        say("WARN", f"malformed JSON -> HTTP {r.status}, code {code} (expected 400 or -32700)")
    check_leaks("malformed JSON", r)

    if args.call:
        try:
            call_args = json.loads(args.args or "{}")
        except ValueError as e:
            say("FAIL", f"--args is not valid JSON: {e}")
            return
        print(f"\n== tools/call {args.call}")
        r, j = c.rpc("tools/call", {"name": args.call, "arguments": call_args})
        if not isinstance(j, dict):
            say("FAIL", f"tools/call: HTTP {r.status} {r.body[:200]}")
            return
        if "error" in j:
            say("FAIL", f"tools/call JSON-RPC error: {j['error']}")
            return
        result = j.get("result") or {}
        texts = [b.get("text", "") for b in result.get("content", []) if b.get("type") == "text"]
        total = sum(len(t) for t in texts)
        say("WARN" if result.get("isError") else "PASS", f"isError={bool(result.get('isError'))}, {len(texts)} text block(s), {total} chars")
        if total > 25_000:
            say("WARN", "result over 25k chars; large results crowd the AI's context")
        if texts:
            print("---- first 600 chars ----")
            print(texts[0][:600])
            print("-------------------------")
        check_leaks("tools/call", r, level="WARN")


def main():
    ap = argparse.ArgumentParser(description="Outside-in smoke test for a remote MCP server (Streamable HTTP).")
    ap.add_argument("url", help="the MCP endpoint URL (https://...)")
    ap.add_argument("--call", help="name of ONE read-only tool to call (needs MCP_TOKEN)")
    ap.add_argument("--args", help="JSON arguments for --call", default="{}")
    ap.add_argument("--protocol-version", default=DEFAULT_PROTOCOL, help=f"protocolVersion to request (default {DEFAULT_PROTOCOL})")
    ap.add_argument("--timeout", type=int, default=20)
    args = ap.parse_args()

    if not args.url.startswith("https://") and not args.url.startswith("http://localhost") and not args.url.startswith("http://127.0.0.1"):
        print("Use an https:// URL (plain http only for localhost).", file=sys.stderr)
        sys.exit(2)
    token = os.environ.get("MCP_TOKEN", "").strip() or None
    if args.call and not token:
        print("--call needs MCP_TOKEN in the environment.", file=sys.stderr)
        sys.exit(2)

    c = Client(args.url, token, args.protocol_version, args.timeout)
    print(f"MCP smoke test: {args.url} (token: {'yes' if token else 'no'})")
    reachable, prm_url = check_unauthenticated(c, args)
    if not reachable:
        sys.exit(1)
    check_oauth_discovery(c, prm_url)
    if token:
        check_authenticated(c, args)
    check_origin(c)
    if not token:
        say("INFO", "set MCP_TOKEN to run the authenticated checks")

    print(f"\nSummary: {COUNTS['PASS']} pass, {COUNTS['WARN']} warn, {COUNTS['FAIL']} fail, {COUNTS['INFO']} info")
    sys.exit(1 if COUNTS["FAIL"] else 0)


if __name__ == "__main__":
    main()
