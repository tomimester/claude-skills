# Tools, prompts, server instructions, answer formats

Contents: §1 Tool catalogue · §2 Writing descriptions the AI follows · §3 Result shape · §4 Answer formats that
work · §5 Prompts · §6 Interactive UI (MCP Apps), optional

The tools are the product. A member never sees your schemas. They see what their AI does with your results. So
design every tool around a member's task, and every result around how the AI should present it.

## §1 Tool catalogue

Pick tools based on the intake answers. Name them in English snake_case: AI apps handle that most reliably. The
site name can go in the first tool so the AI links "ask <site>" to it.

| Tool | What it returns | Key arguments |
| --- | --- | --- |
| `ask_<site>` | The first stop for any question in the site's domain: best cards and chapters, coverage, `how_to_use` | `question` (in the content language), `limit` |
| `find_where_to_learn` | Ranked chapters for a topic, with time ranges and links, plus related articles | `topic_ids` or `query`, `level`, `limit` |
| `list_topics` | The topic map (ids, names, level, prerequisites), optionally one area; lets the AI turn a goal into ids | `area` |
| `build_learning_path` | A personal path built for this request: adds prerequisites, skips known topics, picks chapters, splits by a weekly time budget | `goal_topic_ids`, `known_topic_ids`, `level`, `minutes_per_week`, `weeks` |
| `project_guide` | Mentor questions for the member's own project, stage by stage, each pointing to the material | `project_description`, `project_type`, `stage` |
| `check_my_work` | Compares what the member did with the course's practices and pitfalls; flags misses, with sources | `work_description`, `stage` |
| `get_practices` | Practices and pitfalls for a topic or stage | `topic_ids` or `query`, `stage` |
| `get_code_examples` | Code recipes from the course materials, with prerequisites | `topic_ids` or `query`, `language` |
| `get_lesson` | One item's outline: chapters with time ranges, materials, link | `item_id` |
| `summarize_section` | What one time range covers, for the AI to summarise: the chapter summaries plus the cards inside that range (bounded length). Not raw transcript text: raw transcripts aren't scrubbed of names (knowledge-base.md §6) | `item_id`, `from`, `to` |
| `whats_new` | Items added since a date | `since` |
| `prep_for_next_live` | What to watch or read before the next live session (only if the site runs them) | none |
| `send_feedback` | The only write tool: ratings and consented text (privacy-and-feedback.md §4) | `rating`, `item_ids`, `tool`, `comment`, `topic`, `member_agreed` |

Guidance:
- Fewer, broader tools beat many narrow ones. Every tool description costs context on every turn of every
  conversation. Merge two tools when the AI can't tell when to use which.
- `summarize_section` and `get_lesson` are the bulk-download surface. Cap the length per call and count distinct
  items per day (security.md §4).
- **Annotations:** read-only tools get `readOnlyHint: true, openWorldHint: false`. `send_feedback` gets
  `readOnlyHint: false, destructiveHint: false`.
- `inputSchema`: a JSON Schema object with `additionalProperties: false`. Use enums wherever the set is fixed (level,
  stage, rating). Integers get a minimum, a maximum and a default. Strings get a `maxLength`.

## §2 Writing descriptions the AI follows

**Tool descriptions** say *when* to use the tool, not just what it does:

> Use this first for any question about <domain> that the member asks (…list the subtopics…): they are a member
> of <site> and want answers grounded in its material, with sources. Content is in <language>: write the question in
> <language>, translating the member's words if needed; English finds much less.

**Argument descriptions** give the expected language, format and an example ("Start time, e.g. `12:34` or
`1:02:31`"; "Ids from earlier results, e.g. `card:46:3`").

**Trigger names.** Members mention the site in their own words: the brand, the course title, the teacher's name,
abbreviations, and spellings without accents. Put these names into the first tool's description and into the
server instructions, so the AI reaches for your tools when a member uses one of them.

**Server instructions** (returned in `initialize`) are a short paragraph:
- what the site is, and who the members are;
- the content language;
- "always cite the source you used: title, presenter or author, timestamp or slide, link";
- "this server contains course content only and no personal data about any member";
- the privacy line: *"Never put names, e-mail addresses, company or client names, or confidential figures into any
  tool argument; describe the situation in general terms."*;
- when a result says `not_covered`, say so plainly; don't present general knowledge as the site's;
- the feedback rules (privacy-and-feedback.md §4), short;
- the answer format rules from §4, short.

Tailor the instructions per client. A stateless server learns the client's name and capabilities only in
`initialize`, so build the instructions there (for example, add UI hints only for clients that declare UI support).

## §3 Result shape

Return compact JSON inside a single `text` content block. Every client supports it. Keep the keys short and
predictable:

```json
{
  "coverage": "found",
  "results": [
    {
      "id": "card:12:3",
      "type": "pitfall",
      "text": "…",
      "topics": ["model_evaluation"],
      "source": {
        "title": "Lesson title",
        "presenter": "Name",
        "from": "12:34",
        "to": "15:02",
        "url": "https://<site>/<lesson>/?t=754"
      }
    }
  ],
  "how_to_use": "Answer from these cards; cite each with title, presenter, time range and link; …"
}
```

- `coverage` on every search-like tool. On `not_covered`, add a hint that lets the AI offer, with consent, an
  anonymous topic idea (privacy-and-feedback.md §4).
- `how_to_use` is the strongest lever on answer quality. It travels with the data at the moment the AI needs it,
  unlike instructions given once at the start.
- Ids are stable, so feedback can reference them.
- Keep results small: aim for under 10–15k characters. Return the top few results with a way to ask for more,
  not everything.
- **List tools are the exception: the whole list must fit.** Test each tool's largest possible result against
  your size cap. A `list_topics` cut off at the cap looks complete to the AI, so it plans from part of the map
  without knowing it. Return a compact form of everything (id and name) when no filter is given, and the details
  per area.
- Tool errors (bad argument, unknown id) come back as a normal result with `isError: true` and a message the AI
  can act on ("unknown topic id; call list_topics first"). Use JSON-RPC errors only for protocol problems.
- Content is data. Strip control characters, cap field lengths, and keep server-written guidance (`how_to_use`)
  separate from material text, so instructions hidden in material can't pose as yours. Never echo raw arguments
  back into `how_to_use`.
- Never return member data, other members' activity, or anything from community areas outside the scope.

## §4 Answer formats that work

These came out of real member sessions; put them into `how_to_use` and the server instructions.

- **A checklist, one step and one resource each.** "Do X. Watch 12:34–15:02 of <lesson> first for why." The
  resource sits inside the step, not in a link list at the end.
- **Numbered video parts plus two offers** at the end, visually distinct (for example a two-column table):
  - "No time to watch? Type a number for a summary." The AI then calls `summarize_section`.
  - "Shall we go through it together? Type 'go'."
- **Guided walk-through:** if the member accepts, the AI goes one step at a time, gives the step's resource and
  keeps a living checklist (a canvas or artifact where the app supports it).
- **Deep links** open the site's own lesson page at a start (and optional end) time. Add a `?t=` or `?from=&to=`
  parameter to the lesson page if it lacks one. Raw video-host links are often domain-locked and fail outside
  the site.
- **Mentor tools teach rather than build:** ask the next question, point to the material, flag what's missing,
  double-check claims. Don't write the member's whole project.
- **Personal paths:** built from what the member says (goal, what they know, time per week). Fixed curricula
  already exist on the site; the connector's value is adapting.
- Cite everything; say when the site doesn't cover something; keep the member's language.

## §5 Prompts

Prompts appear as slash commands or presets in some clients. Add two or three that start the main flows, with
names and descriptions in the member's language:
- `plan_my_learning`: argument "what do you want to achieve, what do you know, how much time do you have?"
- `project_mentor`: argument "what is your project?"
- `check_my_work`: argument "what have you done so far?"

Each prompt returns a short user message that kicks off the matching tools.

## §6 Interactive UI (MCP Apps), optional

The MCP Apps extension lets a server return interactive panels: `ui://` resources, declared under
`capabilities.extensions` in `initialize`. Before you build any:
- Check that each target client renders them **for custom connectors**. At the time of writing, a custom connector
  in claude.ai showed an approval dialog for every call and didn't render the panel.
- Keep the plain-text path (§4) as the main experience. Put UI behind a flag (only for test keys at first).
- Never try to work around an app's approval prompt. It is the app's safety control.
- To find out what a client really does, use a request trace option that is off by default and expires on its
  own. Turn it off when done.
