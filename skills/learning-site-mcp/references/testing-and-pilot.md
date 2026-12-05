# Testing, pilot, rollout

Contents: §1 Smoke test · §2 Quality test · §3 Client test matrix · §4 Write-path and mail tests · §5 Pilot ·
§6 Rollout and monthly report

## §1 Smoke test

`scripts/mcp_smoke_test.py` checks a deployed server from the outside, using only the Python standard library:

```bash
# Without credentials: 401 + WWW-Authenticate, OAuth discovery, bad token refused, no internals in errors
python3 scripts/mcp_smoke_test.py https://<site>/mcp

# With a personal key or access token (read from the environment, so it stays out of shell history)
read -rs MCP_TOKEN && export MCP_TOKEN
python3 scripts/mcp_smoke_test.py https://<site>/mcp

# Also run one read-only tool
python3 scripts/mcp_smoke_test.py https://<site>/mcp --call ask_<site> --args '{"question": "…"}'
```

It makes a handful of requests, two of them deliberately unauthenticated. Those count toward failed-auth limits,
which is harmless at this volume. It never calls a tool unless you pass `--call`, so it creates no data; don't
point `--call` at `send_feedback` on production. Run it after every deploy that touches the endpoint or auth.

## §2 Quality test

A fixed question set with expected answers turns "search feels better" into a number. Build it at the end of
Phase 3, before tuning anything.

- **Questions:** 40–60, phrased the way members actually ask, in the members' language. Good sources:
  - anonymised onboarding answers;
  - support e-mails;
  - forum thread titles;
  - the owner's own list.
  Mix easy lookups, vague goals ("I want to get into X"), project questions, and some questions the site truly
  doesn't cover.
- **Expected results:** the item(s), and the time range where possible, that a good answer must cite; or
  `not_covered`.
- **Holdout:** set aside about a third as a holdout and never look at its results while tuning. Score it only at
  the end, to see whether the tuning generalised or just memorised the tuning set.
- **Metrics:**
  - the expected item appears in the top 3;
  - the right minute or chapter appears in the top 3;
  - the coverage verdict is correct (especially no false `found` on uncovered questions);
  - the result size.
- **Runner:** call the tool functions directly (no HTTP needed), write a results file, and compare it with the
  previous run. Re-run the whole set after **any** change to search, ranking, aliases or the topic map.
- Keep the question set in the private project. It often holds paraphrased member wording, and it would let
  anyone tune against you.

Then do an end-to-end check: ask 8–10 of the questions in a real AI app connected to the server. Judge the
answers, not just the tool results: Did it cite? Did it link the right minute? Did it say "not covered" honestly?

## §3 Client test matrix

| App | Auth | The owner checks |
| --- | --- | --- |
| claude.ai (web, then desktop or mobile) | OAuth | Connect, 3–5 questions, citations and links work, Disconnect cuts access, reconnect |
| ChatGPT | OAuth | The same; also that it calls the tools rather than answering from memory |
| Claude Code | Key | `claude mcp add …`, one question, one learning path, revoke the key → refused |
| Cursor / other editor | Key | Optional; config snippet works |

The owner does the UI parts. You confirm from the log (tool, status, time; no text) that the calls arrived as
expected, and from the OAuth log that a token refresh happened after the first hour.

## §4 Write-path and mail tests

- Test anything that writes (key creation, revoke, feedback insert, suspension, OAuth code and token issuing)
  on staging or inside a database transaction that you roll back. Never against live member data.
- Catch outgoing mail in tests (e.g. a mail filter that records and cancels) and check the content. Make sure
  test runs from CLI can never send real mail.
- Persistent object caches keep values written during a rolled-back transaction. Flush them, or avoid cached
  writes in tests.
- Rate-limit tests trigger real limits and may pollute event logs. Run them from a known IP, then clean up only
  the entries your test created.

## §5 Pilot

- **Who:** an invited group, for example the 30–100 most active members right now. Active members give fast
  feedback and actually use it. Add named extra testers only on the owner's say-so.
- **Comparison group:** the next most active members of similar size, who don't get access yet. Comparing
  retention between the two groups after 2–3 months is the honest test of whether the connector keeps people
  subscribed. Leave the hand-picked extra testers out of the comparison.
- Save the pilot snapshot as member ids only (pilot, comparison, extras, date and rank range) in a private project
  file.
- **Access control:** an allowlist setting the endpoint checks on every call; the member page shows the connector
  only to allowlisted members.
- **Announcement:** a short e-mail to the pilot, sent through the site's own e-mail tool (add an audience segment
  that reads the allowlist). Present it as a live feature members can use now, not a "test". Link to the member
  page.
- **First check, after about a week:**
  - active members, calls per active member, returning members;
  - apps used, ratings, `not_covered` by topic;
  - alerts;
  - open bug reports, to go through with the owner. Never fix them automatically.

## §6 Rollout and monthly report

- **Monthly report e-mail** to the owner:
  - usage trend;
  - top topics and items;
  - `not_covered` by topic, plus the consented topic ideas;
  - items with "wrong" or "outdated" ratings;
  - alerts.
  Text from members appears only as consented anonymous topic ideas, labelled as member-written data.
- **Widen access** in steps (the next activity band, then all members). Before each step, check the daily cap
  against real usage and update the member page.
- **Keep the KB current:** an enrichment pass for every new item, then `whats_new` picks it up.
- Keep the kill switch and the suspend button working. Test the kill switch once after every major change.
