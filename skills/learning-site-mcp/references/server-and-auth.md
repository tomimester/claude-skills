# Server, platform notes, keys, OAuth sign-in, member page

Contents: §1 The endpoint (Streamable HTTP) · §2 Platform notes · §3 Personal keys · §4 OAuth 2.1 sign-in for
claude.ai and ChatGPT · §5 Member page and client setup

MCP moves quickly. Before building, read the current specification at modelcontextprotocol.io: the "Transports"
and "Authorization" pages, plus the changelog. Support the newest revision and a few older ones. This file
describes the shape that worked with claude.ai, ChatGPT and Claude Code in late 2026.

## §1 The endpoint (Streamable HTTP)

- **One HTTPS URL** (e.g. `https://<site>/mcp`), and it only accepts JSON-RPC over POST. A `GET` (asking for a
  server-to-client event stream) gets `405`, because a read-only content server doesn't need to push anything.
- **Stateless.** Authenticate every request on its own, and don't issue `Mcp-Session-Id`. That keeps it simple
  and cache-free, and it runs on serverless platforms. The catch: the client's name and capabilities arrive only in
  `initialize`, so anything that depends on them must be decided in that response.
- **Requests:** the client sends `Accept: application/json, text/event-stream`. You may answer every request
  with one `application/json` JSON-RPC response; you don't need to stream.
- **Notifications and responses** from the client (messages without an `id`, e.g. `notifications/initialized`)
  get `202 Accepted` with an empty body.
- **Batches** (a JSON array) were removed from the spec in 2025-06-18. Reject them with a JSON-RPC error.
- **Methods:**
  - `initialize`;
  - `ping` (returns `{}`);
  - `tools/list`;
  - `tools/call`;
  - `prompts/list` and `prompts/get`;
  - `resources/*` only if you expose resources.
  Anything else gets `-32601 Method not found`.
- **`initialize` result:**
  - `protocolVersion`: echo the client's if you support it, otherwise your newest;
  - `capabilities` (`{"tools": {}, "prompts": {}}`);
  - `serverInfo` (`name`, `version`, optional `title`). Keep `title` in plain ASCII: some apps strip accented
    characters from the name they display;
  - `instructions` (tools.md §2).
- **`MCP-Protocol-Version` header** on later requests: accept the versions you support, and answer `400` for an
  unknown one. If the header is missing, the spec says to assume `2025-03-26`.
- **`tools/call`:**
  - the result is `{"content": [{"type": "text", "text": "…"}]}`, with `isError: true` for tool-level errors;
  - unknown tool → JSON-RPC error `-32602`;
  - validate arguments against the schema before running the tool.
- **The `Origin` header:** if it's present and not on your allowlist, answer `403`. The spec asks for this, to
  block DNS-rebinding and browser-based abuse. Compare full origins **exactly**. A prefix or substring match lets
  `https://<site>.evil.example` through.
- **Limits:** request body size (e.g. 64 KB), JSON depth, string length per argument, execution time per call.
- **Caching:** `Cache-Control: no-store` on every response. Exclude the endpoint and all OAuth URLs from page
  caches, CDNs and "optimisation" plugins.
- **Unauthenticated requests:** `401` with
  `WWW-Authenticate: Bearer resource_metadata="https://<site>/.well-known/oauth-protected-resource/<mcp-path>"`
  once OAuth exists (§4). The body is a short JSON-RPC error that tells a human where to get access. It contains
  no data.
- **Kill switch:** one setting makes the endpoint answer `503` with a friendly message to everyone, checked
  before anything else.

**Before choosing paths, check what's already there.** Plugins, frameworks, page builders, caching layers and
hosts increasingly ship their own MCP servers, OAuth servers and agent-discovery files. One of them may already
answer the bare `/.well-known/oauth-protected-resource` or `/.well-known/oauth-authorization-server` URL, with
metadata that points somewhere else. Request those URLs and any `/mcp`-like paths, and list what answers. Then:
- ask the owner whether to switch off the ones they don't use. Each is an extra way in, so list them in the
  security review (security.md §1);
- if a bare discovery URL has to stay with another component, use the path-suffixed forms
  (`/.well-known/oauth-protected-resource/<mcp-path>`, and a path-based issuer if needed), and always send
  `resource_metadata` in `WWW-Authenticate`, so clients never have to guess.

## §2 Platform notes

**WordPress**
- Implement it as a plugin (an always-loaded must-use plugin is good for infrastructure). You can use a REST route
  (`register_rest_route`) for the endpoint as long as you control the status codes, headers and empty `202`
  bodies.
- `/.well-known/oauth-*` URLs need a rewrite rule, or an early `init`/`parse_request` handler. Check that the web
  server passes them through: some certificate (ACME) configs capture all of `/.well-known/`.
- If Bearer tokens never arrive under PHP-FPM/CGI, the server is dropping the `Authorization` header. Pass it
  through with `CGIPassAuth On`, or with a `SetEnvIf Authorization …` rule in Apache.
- Put the KB in custom tables (`dbDelta`), or in a separate database with a SELECT-only user. Use `$wpdb->prepare`
  everywhere.
- For admin and member forms: nonces, a capability check, and POST-redirect-GET.
- Background jobs go on WP-Cron. Make sure real traffic or a system cron actually triggers it.
- With a persistent object cache (Redis, Memcached), `update_option` and transients live in the cache. Rolled-back
  test transactions don't roll those back.
- Exclude the endpoint from caching plugins.
- WordPress REST sends `Access-Control-Allow-Origin: <any origin>` with `Allow-Credentials: true` on every route by
  default. Make sure the MCP route authenticates **only** by Bearer token, never by the login cookie, so a foreign
  page can't ride a member's session. Remove those headers for the route if you can.
- Run tests under WP-CLI with mail suppressed (a `pre_wp_mail` filter, or a "never from CLI" guard in your
  mailer).

**Node / Next.js**
- Use the official TypeScript SDK (`@modelcontextprotocol/sdk`) with its Streamable HTTP server transport in
  stateless mode (no session id generator; a fresh server and transport per request), or a hand-rolled route
  handler. The protocol surface above is small.
- Serverless hosting requires the stateless design anyway. Keep the KB in Postgres/SQLite or in a bundled JSON
  index.

**Python** (Django, Flask, FastAPI)
- Use the official `mcp` SDK (FastMCP) with the streamable HTTP transport in stateless mode and JSON responses,
  mounted under the existing app. Alternatively, write a plain view that implements the methods above.

**Hosted LMS or community** (no custom code)
- Run a separate small service on a subdomain you control (a small VPS, or a serverless function with a
  database), holding the exported KB.
- Check membership through the platform's API, webhooks (keep a member table in sync) or SSO.
- If the platform offers OAuth/OIDC, put it behind your authorization server's login step. If not, use an
  e-mail magic link checked against the synced member list.

SDK APIs change between releases. Check the current SDK README before writing code against it.

## §3 Personal keys

Keys are for clients that take a header in a config file: Claude Code, Cursor and other editors, scripts.

- **Format:** a recognisable prefix plus at least 32 random bytes (e.g. `<site>mcp_` + 43 base62 characters). The
  prefix helps humans and secret scanners spot a leaked key.
- **Storage:** only a SHA-256 hash of the key. That's enough for high-entropy random keys; slow password hashes
  aren't needed. Look keys up by hash, so there's no plaintext comparison at all.
- **Lifecycle:**
  - show the key **once**, at creation;
  - the member gives it a label;
  - store the creation date and last-used day (day granularity is enough);
  - revoking takes effect on the next call;
  - cap the active keys per member (e.g. 5).
- **Every call:** resolve key → member, check that membership is active and that the member isn't suspended,
  then serve. A lapsed membership stops access on the next call, with no cleanup job needed.
- **Transport:** `Authorization: Bearer <key>` only. Never accept keys in the URL: query strings end up in access
  logs, browser history and referrers.
- Never accept a password through MCP, and never add a login API that skips two-factor authentication. OAuth (§4)
  goes through the site's normal login, two-factor included.
- E-mail the member when a key is created (security.md §4).

## §4 OAuth 2.1 sign-in for claude.ai and ChatGPT

Connectors in claude.ai (web, desktop, mobile) and ChatGPT can't take a pasted header. They sign in with OAuth.
The member clicks Connect, logs in on your site, approves, and is done.

**Flow**
1. The app calls the MCP URL without a token and gets `401` + `WWW-Authenticate: Bearer resource_metadata="…"`.
2. It reads your **Protected Resource Metadata** (RFC 9728) at
   `/.well-known/oauth-protected-resource/<mcp-path>` (also serve the bare path), which contains:
   `resource` (the exact MCP URL), `authorization_servers` (your issuer), `scopes_supported`,
   `bearer_methods_supported: ["header"]`.
3. It reads your **Authorization Server Metadata** (RFC 8414) at `/.well-known/oauth-authorization-server`, which
   contains:
   - `issuer`, `authorization_endpoint`, `token_endpoint`, `revocation_endpoint`;
   - `response_types_supported: ["code"]`;
   - `grant_types_supported: ["authorization_code", "refresh_token"]`;
   - `token_endpoint_auth_methods_supported: ["none"]`;
   - `code_challenge_methods_supported: ["S256"]`;
   - `client_id_metadata_document_supported: true`;
   - `scopes_supported`.
4. It sends the member to `authorize` with:
   - `client_id` = an HTTPS URL of its **Client ID Metadata Document** (CIMD);
   - PKCE `code_challenge` (S256);
   - `redirect_uri`, `state`, `scope`;
   - `resource` = your MCP URL (RFC 8707).
5. Not logged in → your normal login page (with two-factor), then back. Logged in → a consent screen. Allow → a
   one-time code to the app's callback, with `iss` (RFC 9207).
6. The app swaps the code at `token` for a short-lived access token and a refresh token, then calls MCP with the
   Bearer token.

**Client identification:** prefer CIMD to Dynamic Client Registration. The 2025-11-25 spec made CIMD the
recommended way, later revisions move away from DCR, and in late 2026 the major AI apps used CIMD.
- Accept only `client_id` URLs on an **allowlist**: the AI apps you support. Then fetch only those documents,
  which removes the server-side request forgery surface. A host-only allowlist is too loose, and exact URLs are
  too strict: some apps use one fixed document, others a document per connection. Use exact URLs plus a few
  strict, anchored patterns.
- Fetch with HTTPS only, a short timeout, a size cap and no redirects. Cache good documents for hours and failed
  fetches for minutes, so a bad client_id can't make you fetch in a loop.
- The document's `client_id` must equal the URL. The `redirect_uri` must match one of the document's
  `redirect_uris` exactly, **and** your own allowlist. If the redirect is invalid, show an error page and never
  redirect.
- If a client you need supports only DCR, add a registration endpoint with strict validation: a rate limit, a
  redirect allowlist, and expiry of unused registrations.

**Known clients** (as seen in late 2026; these change, so check each app's current documentation and your OAuth
log before relying on them):

| App | `client_id` (CIMD) | `redirect_uri` |
| --- | --- | --- |
| claude.ai (web, desktop, mobile) | `https://claude.ai/oauth/mcp-oauth-client-metadata` | `https://claude.ai/api/mcp/auth_callback` |
| Claude Code | `https://claude.ai/oauth/claude-code-client-metadata` | loopback: `http://localhost:<port>/…` or `http://127.0.0.1:<port>/…` |
| ChatGPT | `https://chatgpt.com/oauth/client.json` | `https://chatgpt.com/connector_platform_oauth_redirect` |
| ChatGPT, per connection | `https://chatgpt.com/oauth/<id>/client.json` | `https://chatgpt.com/connector/oauth/<id>` |
| Codex | `https://chatgpt.com/oauth/codex/<id>/client.json` | loopback |

- **Loopback redirects** (native apps on the member's computer) pick a port at run time. Compare scheme, host and
  path, and accept any port (RFC 8252 §7.3).
- **ChatGPT uses its stable client only if your authorization response carries `iss`** (RFC 9207). Without it, it
  falls back to per-connection documents. Send `iss` on every authorization response, and accept the pattern too.
- A client document may offer several token-endpoint auth methods (e.g. `private_key_jwt` and `none`). If you
  support only `none`, use the intersection.
- Store the app's display name with each connection, and use it in the call log and on the member page.

**Authorize endpoint**
- Require `response_type=code`, PKCE S256 (refuse `plain` or a missing challenge), and a known client and
  redirect. If `resource` is present, it must equal your MCP URL.
- **Custom login pages can break long return URLs** (double decoding, length limits, stripped parameters). Park
  the validated request on the server under a random handle with a short TTL, send the member to login with just
  `?resume=<handle>`, and continue from the stored request.
- **Consent screen:**
  - the app's name and the **host the code will go to**;
  - what it can access (read-only course content, nothing personal);
  - Allow and Deny buttons;
  - a CSRF nonce and anti-framing headers (`X-Frame-Options: DENY` or `frame-ancestors 'none'`).
- **Not eligible** (not a member, not in the pilot, suspended): a friendly page in the member's language that
  explains why. No code is issued.

**Codes and tokens**
- Codes are random, single-use, short-lived (60 seconds to 10 minutes) and stored hashed. Each is bound to client,
  redirect, PKCE challenge, resource and member.
- **Code reuse** means a code was intercepted. Revoke everything issued from it and alert the owner.
- Access tokens last about 1 hour. Refresh tokens last weeks to a few months and are **rotated on every use**.
  Allow a short grace window for network retries. A later replay of an old refresh token means theft: revoke the
  connection and alert.
- Store only token hashes. Bind each token to its connection row and to the MCP URL (audience), and refuse
  tokens issued for another resource.
- The token endpoint returns RFC 6749 JSON errors (`invalid_grant`, …). The revocation endpoint (RFC 7009) always
  answers `200`.
- Use one read-only scope (e.g. `content`).

**Connections are keys.** Store each OAuth connection as a row in the same table as personal keys (with a kind
field). The daily cap, the call log, suspension, the member page's Disconnect and the membership check then work
identically, with no second code path to get wrong.

**Rate limits and logs:** rate-limit `authorize`, `token` and `revoke` per IP. The AI apps' servers call `token`
from their own shared ranges, so those ranges need to be exempt or pooled (security.md §4). Keep an OAuth event log
for debugging, with no tokens or codes, and cap noisy anonymous events (bad client, bad redirect) per hour so
probes can't fill it.

**Test live:** the owner connects each app (claude.ai: Settings → Connectors → add a custom connector with the MCP
URL; ChatGPT: its connector or app settings, in developer mode if needed; menu paths change, so check the apps'
help pages). Then:
- ask one question;
- disconnect on your member page and check that the next call is refused;
- reconnect;
- after an hour or more, confirm in the OAuth log that a token refresh succeeded;
- check that the call log names the app correctly, not with a generic label.

## §5 Member page and client setup

The connector gets its own page in the member area (not buried in account settings), with a short in-page
contents menu:

1. **What it is:** one paragraph, plus three or four example questions. What it can and can't do (course content
   only).
2. **Privacy box:** what your AI sends us (tool calls with short queries), what we keep (which tools were used
   and what we returned, not your text), what we never see (the rest of your conversation). Link to the privacy
   policy.
3. **Connect:** the server URL with a copy button, then a short tab or section per app:
   - **claude.ai / Claude desktop / mobile:** Settings → Connectors → add custom connector → paste the URL →
     Connect → log in → Allow. Note which plans can add custom connectors.
   - **ChatGPT:** the current connector or app steps (developer mode if required).
   - **Claude Code:** `claude mcp add --transport http <name> <url>`, then sign in when it asks (OAuth with a
     loopback redirect). Or use a key: add `--header "Authorization: Bearer <key>"`. The key ends up in the config
     file, so treat that file like a password. Members signed in to claude.ai may already see the connector in
     Claude Code, inherited from their claude.ai account, with no setup at all.
   - **Codex:** an `[mcp_servers.<name>]` entry in its `config.toml` with `url` and `bearer_token_env_var` (the
     name of an environment variable that holds the key), or its sign-in flow where available.
   - **Cursor and similar:** an `mcp.json` entry with `url` and `headers.Authorization`. An app started from the
     Dock or Start menu doesn't see variables set in the shell, so the key usually goes literally into the file.
     Some versions ignore custom headers when the server also offers OAuth; only a live test settles it.

   Check each app's current setup docs before writing these steps: the commands and menu paths change.
4. **Connected apps:** app name, connected since, last used (day), and a Disconnect button.
5. **Keys:** create with a label (shown once, with copy), list, revoke.

Page mechanics:
- members only;
- anti-framing headers;
- nonces on every form;
- POST-redirect-GET, so a refresh never repeats an action;
- a new key is displayed once from the server-side state, never via the URL;
- **owner-editable texts.** Owners want to reword the page often, and the privacy box changes with the legal
  text. Keep each heading and text block as a field with a default in code. Store only the fields the owner
  changed, so later default changes still reach the untouched ones, and offer a reset per field. Lists, forms and
  buttons stay in code. Sanitise what the owner saves as HTML.

**Optional Claude Code plugin:** a small plugin with an `.mcp.json` whose `Authorization` header reads from a
sensitive user-config value, served from your site through a `marketplace.json`, gives members a two-command
install. Check the current Claude Code plugin docs for the manifest fields, and pin a checksum for the archive.
