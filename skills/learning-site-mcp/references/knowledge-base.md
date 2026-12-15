# Knowledge base: inventory, enrichment, topic map, search

Contents: §1 Inventory · §2 Collection · §3 Chapters and cards · §4 Topic map · §5 Owner review and freezing ·
§6 Privacy, rights, exclusions · §7 Storage, import, admin · §8 Search

The knowledge base (KB) is what makes the connector worth more than a site search. It holds the material cut into
answer-sized pieces, each tied to an exact source and to a shared topic map. Build it offline, in a private working
folder, with scripts you can re-run. Then import it into the site.

## §1 Inventory: find every place content lives

Before collecting anything, map where material actually sits. On real sites it is spread out:

| Where | Typical miss |
| --- | --- |
| Lesson or course body | Links in the description to articles, papers or talks |
| Page-builder or custom blocks | Q&A sections, "notes" blocks, extra embedded videos |
| Video platform | Captions or subtitles, including auto-generated ones; chapter markers |
| Attachments | Slide PDFs, notebooks, datasets, zip bundles of course material |
| Separate systems | Code repositories, a blog, a newsletter archive, recordings of live sessions |

Write an inventory table: item id, title, type, length, transcript (yes / auto / no), materials, deep link, and in
scope (yes/no) with the reason. The owner signs it off. The deep-link column records how a member can be sent to
the exact spot: a start time on the lesson page, an anchor in a guide, or nothing. Some content types usually
have no deep link, such as Q&A recordings, bonus videos hosted elsewhere, or newsletter archives. Decide with the
owner how each is cited, and which external links members may get at all.

Keep a missing-materials list (slides that were never uploaded, lessons without captions) as a separate item for
the owner. It is not a blocker unless they say so.

Scope is a product decision. "Everything" is rarely right: basics courses can drown out the specialist material
members actually come for. Ask which collections are in, and write down why the others are out.

## §2 Collection

- Work in a private folder **outside the web root**, readable only by your user. Raw transcripts, redaction lists
  and exports must never be downloadable. Check with an HTTP request that nothing is reachable.
- Make the collector idempotent and resumable. Store each item's source URL and the date you collected it.
- Prefer existing captions (VTT/SRT from the video host). Auto-generated captions work as a source, but expect
  wrong technical terms and names, and fix them during enrichment. Transcribe only what has no captions.
- Keep the raw collected files unchanged. Enrichment writes new files next to them.

## §3 Chapters and cards (enrichment)

Enrichment means a careful reader (an agent working through the material in sessions, or a batch job) turns
each item into structured pieces. Write a short spec file first, with the card types, the naming rule and the
fields. Then add a validator script, and enrich item by item.

**Chapters** (for video and audio): 5–20 per hour. Each has `from`/`to` timestamps, a title and a one- or
two-line summary. Members get sent to a chapter, not to "the video".

**Cards**: short, self-contained statements in the content language, each with a source pointer.

| Type | Example shape |
| --- | --- |
| `practice` | "Do X before Y, because Z" |
| `pitfall` | "A common mistake is X; it shows up as Y; avoid it by Z" |
| `definition` | A term explained the way this course explains it |
| `example` | A concrete case from the material |
| `tool_tip` | How the course uses a specific tool |
| `code_recipe` | A runnable snippet from the materials, with what it does and its prerequisites |

Each card has these fields: `id` (stable, e.g. `card:<item>:<n>`), `type`, `text`, `source`
(`item_id`, `from`/`to`, or slide or page), `topics` (ids from §4), optional `stage` (where in a project it
applies), `level`.

The validator checks:
- the schema;
- that timestamps fall inside the item's length;
- that every topic id exists;
- that no e-mail addresses, phone numbers, IPs or forbidden names appear (§6);
- the length limits.

Run it on every item before moving on.

**Errors in the material:** fix them in the card with a short "corrected compared with the original" note, and
report them to the owner. Never silently copy a known error into answers.

## §4 Topic map

The topic map is the shared vocabulary. Search, learning paths, coverage, feedback and analytics all depend on it.

- Each topic has:
  - a stable `id` (snake_case);
  - names in the content language and in English;
  - an `area`;
  - a `level` (beginner / intermediate / advanced);
  - `prerequisites` (topic ids);
  - `aliases`: synonyms, English terms, common word forms, abbreviations.
- Size it to the library: roughly 100–250 topics for a mid-size course library, grouped into 10–20 areas.
- Check that the prerequisites have no cycles (a DAG check in the build script).
- Tag every card and chapter with 1–3 topics. Auto-tag first, then have a human review it.
- Generate a coverage report: segments, cards and minutes per topic. Use it to find tagging mistakes. **Don't
  turn low counts into "content gap" claims** without checking the other content surfaces and asking the owner.
  The material is often there, just outside the corpus you built.
- Optionally add project stages (e.g. concept, data, build, evaluate, communicate), each with a few mentor
  questions that point to cards. Use project types (analysis, experiment, build) when the domain needs them. These
  stages drive the mentor tools.

## §5 Owner review and freezing

- Build a review page (an HTML page or a shared document) for each item, showing chapters, cards and topics.
  Give a running summary of what was decided.
- The owner's decisions go into a reviewed file for each item. The auto-tagger never overwrites a reviewed file;
  a change to a single card goes through a small command that edits that one record.
- After import, owner edits in the admin screen are marked `locked`. A re-import skips locked rows. Otherwise the
  next rebuild silently reverts the owner's work.

## §6 Privacy, rights and exclusions

- **Naming rule** (decide it with the owner). A good default: only the hosts and the item's own presenter or
  author are named. Well-known public figures cited as subject matter (book authors, researchers) can stay. Other
  private people mentioned in recordings (audience members, colleagues, clients) are removed or generalised.
- Remove e-mail addresses, phone numbers, IPs, account names, and customer or company data visible in screen
  shares, slides or notebooks.
- **Redaction lists and raw transcripts stay in the private working folder.** They contain exactly the names you
  removed, so the import must never read them.
- **Rights:** the owner confirms they may use guest teachers' material this way (contract or consent). Record the
  answer in the project.
- **Exclusion list:** an item withdrawn for good goes on a list that the export refuses to violate. A bundle that
  references an excluded item fails to build, so it can't come back from a backup. Delete its raw files when the
  owner asks. Removing an item from the KB doesn't touch the site's own course pages.
- **Scan before every import:**
  - regexes for e-mail addresses, phone numbers, IPs, token-like strings;
  - a check against the names you removed;
  - optionally, a local fuzzy match against the member list.
  That member list is used locally for the check and is never copied anywhere.

## §7 Storage, import and admin

- Put the KB in its own tables (or its own database or schema). The MCP server reads it with a **read-only**
  database user. The only write the connector ever makes is the feedback insert, into a separate table with
  parameterised queries.
- Export the reviewed files into one versioned bundle (JSON), then import it with a script that:
  - skips locked rows;
  - hides items no longer in the bundle instead of deleting them;
  - reports counts.
- The admin screen lists items, lets the owner hide one or edit a card's text and topics (which locks it), and
  shows the coverage summary.
- New content: run an enrichment pass for each new item, review it, export, import. Record "added on" dates so a
  `whats_new` tool works.

## §8 Search

Start simple and measurable. Lexical search over cards, chapter titles and summaries, plus topic matching, gets
far when the topic map is good. Add embeddings only if the quality test (testing-and-pilot.md §2) shows misses
that lexical search can't fix.

- **Normalise:** lowercase, strip accents for matching (keep the original for display), tokenise, and drop a
  stopword list for the content language.
- **Word forms:** inflected languages need stemming or prefix matching. Fixed-length prefixes collide (two
  unrelated words share a prefix), so use two tiers: a long prefix scores fully, a short prefix scores less.
  Tune it with the quality test.
- **Endings after a hyphen:** in agglutinative languages (Hungarian, Finnish, Turkish and others), case endings
  attach to acronyms and loanwords with a hyphen (Hungarian `API-t`, `Git-et`). Drop the part after the hyphen
  from query terms when the part before it is a known term.
- **Aliases:** expand query terms through topic aliases, including English terms used inside non-English content.
- **Concept synonyms:** members often describe a concept without naming it ("run it every five minutes" means a
  scheduler; "people who filled in the form" means leads). Add query-side synonyms for these when the quality test
  or the pilot's gaps show them, and re-run the full set after each addition.
- **Ranking:**
  - a topic match (query → topic ids via aliases) beats a plain word match;
  - card type can break ties (a practice or pitfall for "how should I…", a definition for "what is…");
  - optional bounded feedback weights, counted per voter and capped so ratings can't swamp relevance.
- **Coverage verdict:** `found` when the top results match a topic strongly, `partial` when they match only
  loosely, `not_covered` when nothing relevant clears the threshold. The AI relies on this verdict to say "the
  site doesn't cover this" honestly.
- **Language:** if the content isn't in English, every query argument's description says "write this in
  <language>; translate the member's words if needed". Without that line, AI apps send English and recall drops
  sharply.
