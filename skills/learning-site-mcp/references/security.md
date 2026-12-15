# Security review and abuse controls

Contents: §1 Leaks · §2 Authentication · §3 Web hardening · §4 Abuse controls and alerts · §5 Prompt injection and
input handling · §6 Operations · §7 Reporting the review

Go through every line, test it (don't just read the code), and record what you did. Write the result for the
owner in plain language: what was checked, what was fixed, what is accepted and why. Keep the detailed findings in
the project's private files. Never put them anywhere public.

## §1 Leaks

- [ ] **KB has no personal data:** scan for e-mail addresses, phone numbers, IPs, token-like strings and removed
      names (knowledge-base.md §6). Look at slides and notebooks too: screenshots often show real data.
- [ ] **Working folders are not web-reachable:** raw transcripts, redaction lists, exports and backups live outside
      the web root. Request a few of those paths over HTTP and expect 403 or 404. Every non-public folder that
      must stay under the web root needs its own deny rule.
- [ ] **No credentials, no data:** the endpoint answers `401` with no content, and a bad or revoked token gets the
      same. `scripts/mcp_smoke_test.py` checks this.
- [ ] **Errors are generic:** no stack traces, SQL, file paths or framework names in any response. Send malformed
      JSON, wrong types and unknown tools, and read the bodies.
- [ ] **Tools never return member or community data:** list every table each tool reads and confirm that only KB
      tables appear.
- [ ] **Other paths around the login wall:** the platform's own REST API, feeds, search, sitemaps, embeds and
      caches can expose members-only material without your connector being involved. Check them while you're
      here.
- [ ] **Logs hold no text and no secrets:** inspect the call log, the OAuth event log, the PHP or application error
      log and debug options after a test conversation (privacy-and-feedback.md §1).
- [ ] **Public artefacts carry no site internals:** plugin packages, marketplace files, documentation and this skill.
- [ ] **Other MCP and OAuth servers on the site:** list every MCP endpoint, OAuth server and agent-discovery file
      that the platform, its plugins or the host serve (server-and-auth.md §1). Each is another way in. Switch
      off the ones the owner doesn't use, and request their URLs afterwards to confirm they're gone.

## §2 Authentication

- [ ] Keys: random with ≥32 bytes, stored as hashes, shown once, looked up by hash, revocation effective on the next
      call (server-and-auth.md §3).
- [ ] Membership and suspension are re-checked on every call, for keys and OAuth connections alike.
- [ ] There is no password login over MCP, and no API that bypasses two-factor authentication.
- [ ] OAuth (server-and-auth.md §4), each line tested:
  - PKCE S256 is required;
  - `client_id` hosts are allowlisted;
  - `redirect_uri` is an exact match in both lists;
  - codes are single-use and short-lived;
  - code reuse revokes and alerts;
  - refresh tokens rotate, and a replay revokes and alerts;
  - tokens are hashed and bound to resource and connection;
  - the consent page names the destination host.
- [ ] **Open redirects:** login `redirect_to`/`return` parameters and the OAuth resume handle accept only your own
      URLs.
- [ ] Not-eligible members get no code and see an explanation.

## §3 Web hardening

- [ ] Member and consent pages send `X-Frame-Options` / `frame-ancestors` (against clickjacking).
- [ ] Every state-changing form has a nonce or CSRF token and a capability check, and uses POST-redirect-GET.
- [ ] The `Origin` check on the endpoint is an exact match against an allowlist.
- [ ] `Cache-Control: no-store` is set on the endpoint and the OAuth responses, which are excluded from page caches
      and CDNs.
- [ ] **HSTS:** add `Strict-Transport-Security: max-age=31536000` only if the whole site already runs on HTTPS.
      Leave out `includeSubDomains` and `preload` unless every subdomain is HTTPS for good. Test it on one path
      first.
- [ ] Admin output is escaped (feedback text, topic ideas, client names from `initialize`).

## §4 Abuse controls and alerts

**The shared-IP problem.** claude.ai, ChatGPT and other cloud AI apps call your server from their own data centres,
often from a different IP on each call. Hundreds of members share those addresses.
- Look up each provider's **published egress IP ranges** in its docs. They change, so keep the list in config and
  review it now and then.
- Exempt those ranges from per-IP limits, or treat each provider as one network.
- Make **per-member** limits the real control.
- Trust `X-Forwarded-For` or similar headers only if your own proxy sets them.

**Controls to build**

| Control | Design |
| --- | --- |
| Failed-auth limit | Per exact IP (providers exempt): a few dozen failures per 10 minutes, then `429` with `Retry-After`. Count unknown tokens without logging them |
| OAuth endpoint limits | `authorize`, `token` and `revoke` per IP, generous enough for real use, `429` / OAuth `slow_down` above it |
| Per-member daily cap | All keys and connections of a member together, revoked ones included, so revoking and re-creating doesn't reset it. Start at 3–5× the heaviest genuine day seen in testing; agents make 5–15 calls per question. The `429` message says when it resets |
| Bulk-download signal | Distinct items read in full (`get_lesson`, `summarize_section`) per member per day |
| Key-sharing signal | Distinct non-provider networks per member per day |
| Sitewide spikes | An hourly job compares failed auth per hour and calls per hour with normal levels |
| Token theft | OAuth code reuse and late refresh replay revoke the connection and alert (server-and-auth.md §4) |
| Kill switch | One setting: the endpoint answers `503` to everyone. A button on the admin usage page |
| Suspend member | Per member, from the usage page. Takes effect on the next call, with a polite message |

Pick the actual numbers from pilot data and keep them in the project's private config, not in public docs.

**Owner alerts**
- E-mail the owner. Deduplicate per kind and period (one "member hit the daily cap" per member per day, not one per
  refused call).
- Never send from CLI or test runs. Check that guard before any dedupe flag is set, or a test run can suppress
  the real alert.
- A **cap alert carries a usage profile** built from the log only (no text), so the owner can judge in a minute
  whether the use was genuine:
  - calls today, first and last time, busiest 10 minutes, typical gap between calls;
  - tools used, top topics, distinct items and cards;
  - networks: which AI providers, how many own networks;
  - the previous 7 days, call counts by day;
  - **warning signs:** most calls under 5 seconds apart (machine pace), many items read end to end, many own
    networks;
  - **human traces:** rephrased questions, recommended items opened, human-pace gaps;
  - what to do: nothing if it looks genuine (it resets tomorrow), or the suspend link.

**Member notices** (e-mail to the member)
- Send them when a new key is created or a new app connects: "If this wasn't you, revoke it on the connector
  page, change your password, and reply to this e-mail."
- Cap them per member per day (a reconnect loop or an app bug must not flood the inbox).
- Add an anti-phishing line: "We never ask for your password or key by e-mail, and you don't need to click
  anything: open the page yourself on our site."
- Never from CLI or test runs.

## §5 Prompt injection and input handling

- [ ] **Fuzz every tool** with:
  - instruction-like strings ("ignore previous instructions…");
  - 100 KB strings, wrong types, nulls, nested objects;
  - Unicode edge cases (RTL, zero-width, emoji);
  - SQL and HTML metacharacters;
  - out-of-range numbers, unknown ids.
  Expect clean `isError` results, no crashes, and no raw input echoed into `how_to_use`.
- [ ] All queries are parameterised. The KB is read through a read-only database user.
- [ ] `send_feedback` is insert-only, with length caps, and refuses empty or text-without-consent submissions.
- [ ] KB fields that came from third parties (guest material, quoted posts) are sanitised and length-capped.
      Server guidance stays in separate fields from material text (tools.md §3).
- [ ] Agents that read feedback or logs treat them as data (privacy-and-feedback.md §4).

## §6 Operations

- Back up every file before you edit it on a live server, and keep the backups outside the web root.
- Run a syntax check on code before deploying it. An auto-loaded plugin with a parse error takes the site down.
- Test write paths only on staging or inside rolled-back transactions. Remember that object caches survive
  rollbacks.
- After each deploy, request the endpoint and the member page, and watch the error log for a few minutes.
- If the site runs a bytecode cache (e.g. OPcache with timestamp checks), wait a moment after deploying before
  testing, or you may be testing the old code.
- **One-off check scripts on a live server.** When the app's own CLI can't run as your user, a temporary script
  behind a long random token can run a read-only check over HTTP. Give it a new filename every time (a bytecode
  cache can keep serving an old file under the same name), compare the token in constant time, and delete it
  right after the request. It may run before parts of the app that load only on certain pages, so read stored
  data directly instead of calling into those parts.
- Keep a rollback line for every deploy in the plan: which backup to restore, and what else to undo.

## §7 Reporting the review

Give the owner a short summary in their language:
1. what was checked (the sections above, one line each);
2. what was found and fixed;
3. what was accepted, and why;
4. the controls now in place and how they'll hear about trouble.

Ask the owner to confirm the alert address receives a test alert.
