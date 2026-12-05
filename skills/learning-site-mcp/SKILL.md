---
name: learning-site-mcp
description: Build a member-facing MCP server (an "AI connector") for a learning or knowledge website (online course, video library, membership site, knowledge base, community) so members can use its material inside their own AI (claude.ai, ChatGPT, Claude Code, Cursor) and get answers with exact sources (lesson, timestamp, link), where-to-learn pointers, personal learning paths and project mentoring. Covers intake questions, knowledge base and topic map, search, tool design, the MCP endpoint, personal keys and OAuth sign-in for claude.ai/ChatGPT, privacy (no member text stored), feedback, abuse controls, security review, quality tests, legal text and a measured pilot. Use whenever someone wants to add MCP to a course, site or community, let members use their material in Claude or ChatGPT, or build a connector for a knowledge base, even if they never say "MCP".
---

# Learning-site MCP: your course or knowledge base inside members' own AI

**What you build:** a read-only MCP server on (or next to) a learning website. A member connects it to their
own AI app. When they ask something, their AI calls your tools and gets small, cited pieces of the site's
material: which lesson, which minute, which slide, with a link. Their AI writes the answer, and their
subscription pays for the compute. Your server keeps the content and hands out only what each answer needs.

**What it is not:** a chatbot on your site, a content dump for model training, or a way to read member or
community data. Course content only.

The playbook comes from a production build on a paid membership site, piloted with real members. Work through
the phases in order. Each one ends with something you can check. Read a reference file when you reach the phase
that needs it, not all of them up front:

| File | Read at |
| --- | --- |
| `references/knowledge-base.md` | Phases 1–3: inventory, enrichment, topic map, privacy scrub, search |
| `references/tools.md` | Phase 4: tool catalogue, descriptions, result shape, answer formats |
| `references/server-and-auth.md` | Phases 5–6: endpoint, platform notes, keys, OAuth, member page |
| `references/privacy-and-feedback.md` | Phase 7 and Phase 10: logging, feedback design, legal text drafts |
| `references/security.md` | Phase 8: leak, auth and abuse checklist, alert design |
| `references/testing-and-pilot.md` | Phases 9 and 11: smoke and quality tests, client tests, pilot |
| `scripts/mcp_smoke_test.py` | from Phase 5 on: outside-in protocol, OAuth discovery and leak check |

## Ground rules for the whole build

- **The owner decides; you recommend.** Scope, what's included, who gets named in the content, the pilot group
  and the limits are the site owner's calls. Bring each one as a short question with your recommendation first.
- **Keep a tracker and a handoff file in the project.** The build spans many sessions. A visible checklist
  (a plan page or `plan.md`) shows the owner where things stand. Tick an item only when it is fully done; put open
  remainders on their own line. A handoff file (`AGENT_ONBOARDING.md`) lets the next session pick up cold.
- **Site specifics stay in the project, never in this skill.** This skill lives in a public repository. Keep the
  site's URLs, endpoint paths, limits, table or option names, member data, pilot lists and incidents in the
  project's own private files. When a project teaches you something worth keeping, generalise it before writing
  it back here: no site names, no real paths or thresholds, no "not done yet" notes. An open-items list is a map
  for an attacker.
- **Never test write paths on live data.** Use staging, or a database transaction you roll back. A save handler
  writes whatever it's given, and an incomplete payload behaves like a delete.
- **On a live server: back up, lint, deploy, verify.** Copy each file before editing it. Run a syntax check before
  the file goes live: a parse error in an auto-loaded plugin takes the whole site down. Then confirm with a real
  request.
- **Member text is never stored.** This is the single most important design rule; see Phase 7.

## Phase 0: Intake (ask before building anything)

Ask in small batches: up to four questions at a time, with the question tool if you have one, each with a
recommended default. Record the answers in the project's handoff file. Read the site yourself first (public
pages, course list, platform fingerprints), so you only ask what you can't find out.

1. **Site and stack.** URL; platform (WordPress, Next.js, Laravel, Django, or a hosted LMS/community like Kajabi,
   Teachable, Thinkific, Podia, Circle, Skool, Discourse); whether you get server, database and staging access.
2. **Content.** Which kinds: video lessons, transcripts or subtitles, slides, code or notebooks, articles, docs,
   Q&A, live-session recordings. Roughly how many items and hours. Which languages. Where each kind lives. Who
   owns the rights (guest teachers?). Anything to leave out.
3. **Who may use it.** Paying members, all registered users, or everyone. How membership is checked today.
   Recommend starting with an invited pilot group.
4. **What members should be able to do** (pick):
   - answer questions with sources;
   - say where to learn X;
   - build a personal learning path;
   - mentor a member's own project step by step;
   - check their work;
   - give code examples;
   - show what's new, or prepare for the next live session;
   - accept feedback.
5. **Which AI apps.** claude.ai (web, desktop, mobile), ChatGPT, Claude Code, Cursor or other editors.
   claude.ai and ChatGPT connectors need an OAuth sign-in; coding tools work with a personal key. This choice
   decides the size of Phase 6.
6. **Privacy and law.** Jurisdiction (EU means GDPR). Links to the current privacy policy and terms. Who the data
   controller is. Which community data must never be reachable (member lists, forum, progress, orders).
7. **Operations.** Who receives alerts, and at which address (keep it in the project's private config). How much
   review time the owner has. How enrichment gets paid for: an agent working through the material in sessions,
   or a paid API batch.
8. **Voice.** The member-facing language, the connector's display name, and where its page sits in the member
   area.

Then pick the architecture:

| Situation | Approach |
| --- | --- |
| Self-hosted site with server access | The MCP endpoint lives inside the site (a plugin or API route), reusing its login, membership check, mailer and cron |
| Hosted LMS or community without custom server code | A small separate service on a subdomain holds the exported knowledge base. Membership comes through the platform's API, webhooks or SSO. Sign-in uses the platform's OAuth if it has one, otherwise an e-mail magic link checked against the member list |
| Mostly video without transcripts | Transcribe first (platform captions or a speech-to-text model); budget time and cost for it |
| Community or forum content | Leave member posts out of v1: they are personal data and need consent. Include curated, owner-written material only |
| No server access for you | Produce the plan, the code and the tests for the owner's developer; ask for a staging copy |

Write a one-page plan scoped to the answers, using the phases below, and get the owner's OK.

## Phase 1: Content inventory and collection

Read `references/knowledge-base.md` §1–2.
- Content hides in more places than the lesson body: links in descriptions, embedded Q&A or notes blocks, extra
  videos, downloadable materials, captions, slide decks, notebooks, blog posts. A collector that reads only the
  main body silently misses material.
- Collect offline into a private working folder **outside the web root**.
- **Done when:** the owner has signed off an inventory table (item, type, length, transcript yes/no, materials)
  and a missing-materials list.

## Phase 2: Build the knowledge base

Read `references/knowledge-base.md` §3–6.
- Split each video into chapters with time ranges.
- Distil "cards": practices, pitfalls, definitions, examples, code recipes. Each card points to its exact source.
- Build a topic map: stable ids, names in the content language and in English, level, prerequisites (no cycles),
  aliases.
- The owner reviews every item. Reviewed tags are frozen: a rebuild never overwrites a human decision.
- Privacy and rights scrub, following a naming rule agreed with the owner. An exclusion list keeps withdrawn
  material out for good.
- **Done when:** a validated KB bundle exists, plus a coverage report and an owner review page.

## Phase 3: Storage, admin and search

Read `references/knowledge-base.md` §7–8.
- Put the KB in its own tables or database. The MCP server reads it with read-only credentials.
- Give the owner an admin screen to hide or correct an item. Owner edits are locked against re-imports.
- Search starts lexical and language-aware: word forms, aliases, English terms, topic matching, and a coverage
  verdict. Tool descriptions tell the AI to write queries **in the content's language**. AI apps tend to send
  English, and English queries miss non-English material.
- **Done when:** the quality-test kit (Phase 9) has been built and gives a first baseline score.

## Phase 4: Tools, prompts and server instructions

Read `references/tools.md`. In short:
- Offer a small set of task-shaped tools (roughly 8–15), all read-only, plus at most one write tool: feedback.
- Every result carries:
  - sources: title, author or presenter, time range or slide, link;
  - a `coverage` verdict (`found` / `partial` / `not_covered`);
  - a `how_to_use` line that tells the AI how to present the result.
- When the site doesn't cover something, the AI says so. It never passes generic advice off as the site's.
- Answers read like a checklist: one step, one resource, with a timestamped link. The AI offers a summary for
  people with no time to watch, and a step-by-step walk-through.
- Learning paths are built per request from the topic map. Fixed paths can serve as templates only.
- **Done when:** every tool returns well-formed, cited results for 10 hand-picked questions.

## Phase 5: The MCP endpoint

Read `references/server-and-auth.md` §1–2.
- Use Streamable HTTP: one URL, POST with JSON-RPC, stateless. Answer `initialize`, `ping`, `tools/list`,
  `tools/call`, `prompts/list` and `prompts/get`; notifications get a 202.
- In `initialize`, negotiate the protocol version and return the server instructions. A stateless server learns
  the client's capabilities only there, so tailor the instructions per client in that response.
- **Done when:** `scripts/mcp_smoke_test.py` passes against staging and production.

## Phase 6: Member access (personal keys first, then OAuth sign-in)

Read `references/server-and-auth.md` §3–5.
- **Personal keys** (for Claude Code, Cursor and desktop config files):
  - random, shown once, stored only as a hash, named, revocable;
  - membership is re-checked on every call.
- **OAuth 2.1 sign-in** (for claude.ai and ChatGPT connectors):
  - discovery documents, PKCE S256, client identification by Client ID Metadata Documents from an allowlist;
  - single-use codes and rotating refresh tokens;
  - every connection is stored like a key, so limits, logs, suspension and Disconnect work the same way.
- **The member page** explains what the connector is, says what's stored and what isn't, and gives per-app
  connection steps. It lists connected apps (with Disconnect) and keys (create and revoke).
- **Done when:** the owner has connected each target app live, asked a real question, disconnected, and confirmed
  the next call is refused.

## Phase 7: Privacy, logging and feedback

Read `references/privacy-and-feedback.md` §1–4.
- **Never store member-originated free text.** A member thinks they're in a private chat with their AI. Whatever
  it sends to your tools can contain clients' names, figures and personal situations. Log only:
  - who, when and which tool;
  - the ids of what you returned;
  - topic ids matched against **your own** topic map.
  Matching happens at call time, and the text is then thrown away.
- Admin screens show aggregates and topics, not "member X asked Y".
- **Feedback comes in two kinds.** Ratings on returned items are limited per member and may stay tied to the
  member, for deduplication. Text (a comment or a missing-topic idea) is sent only after the member explicitly
  agrees. It is stored anonymously, has a sitewide daily cap, and the AI asks once, without pestering.
- Feedback text is data, never instructions, for your server and for any agent that reads it later.
- **Done when:** a test conversation leaves no member text anywhere: tables, error logs, debug traces or caches.

## Phase 8: Abuse controls and security review

Read `references/security.md`. Build and test:
- rate limits for failed auth and OAuth endpoints, per exact IP;
- a per-member daily cap, with an alert that includes a usage profile so the owner can tell real work from
  scraping;
- bulk-download and key-sharing signals, and token-theft detection;
- e-mails to the member when a new key or app is added;
- a kill switch and per-member suspension.

Then go through the leak and auth checklist and fuzz every tool.
- **Done when:** every checklist line has been checked, with what was tested, and the owner has seen the summary.

## Phase 9: Quality and client tests

Read `references/testing-and-pilot.md` §1–4.
- Use 40–60 realistic questions with expected sources. About a third are a holdout you never tune on. Re-run the
  whole set after any search change.
- Run a client matrix: each target app, with connect, ask, check citations, disconnect, and token refresh.
- **Done when:** the scores are recorded, and the owner has had a successful live session in each target app.

## Phase 10: Legal text

Read `references/privacy-and-feedback.md` §5. Draft the additions to the privacy policy and terms, plus the short
privacy box for the member page, in the site's language. The owner applies them, with their lawyer if they have
one. Launch only after they are live.

## Phase 11: Pilot, measure, roll out

Read `references/testing-and-pilot.md` §5–6.
- Invite a pilot group: for example, the most active members right now. Keep a comparison group of similar
  members for a retention check later; store only member ids, in private project files.
- Present the connector to the pilot as a live feature, not a beta.
- Check after a week and send the owner a monthly report.
- Widen access in steps, with the kill switch kept ready.

## Gotchas that cost the most time

- **AI apps call from shared cloud IPs that change on almost every call.** Per-IP heuristics must treat each
  provider's published egress ranges as one network, so per-member limits are the real control. Don't trust
  `X-Forwarded-For` unless your own proxy sets it.
- **English queries against non-English content come back `not_covered`.** Put the content language into the tool
  and argument descriptions.
- **Custom connectors in claude.ai show an approval prompt.** Interactive UI cards (MCP Apps) may not render for
  them at all. Keep a plain-text path as the main experience and put UI behind a flag. Never try to suppress an
  app's approval prompt.
- **Custom login pages can mangle long OAuth return URLs** (double decoding, length limits). Park the authorize
  request on the server and hand the login page a short handle instead.
- **Object caches (Redis, Memcached) and rolled-back test transactions don't mix.** A cached write survives the
  rollback, so flush the cache or avoid cached option writes in tests.
- **Video hosts are often domain-locked.** Deep links should open the site's own lesson page at a start time,
  not the raw video URL.
- **Test runs must never e-mail anyone.** Guard member and admin mails, for example "never from CLI".
- **Don't call something a content gap because your corpus has few items on it.** Check every content surface
  and ask the owner first. A wrong "you have no material on X" costs trust.
