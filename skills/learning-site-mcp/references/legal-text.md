# Legal text: privacy policy, terms, member-page box, balancing test

Contents: §1 Before drafting · §2 Legal basis per purpose · §3 Privacy policy section · §4 Terms section ·
§5 Member-page privacy box · §6 Balancing test · §7 Handing over and checking

This is drafting guidance, not legal advice. It is written for the EU (GDPR). Adapt it for other jurisdictions.
Draft in the site's language. The owner publishes the texts, with their lawyer if they have one. If there is no
lawyer, write conservatively and tell the owner which parts a lawyer would normally check. The connector goes
live only after the texts are published.

## §1 Before drafting

- **Read the current privacy policy and terms in full.** Take from them:
  - the controller's exact name, legal form, address and registration numbers. Confirm them with the owner, and
    don't assume: a sole trader and a company the owner also runs are different controllers;
  - the privacy contact, and the data protection officer if there is one;
  - the sections you can refer to instead of repeating them: the hosting and e-mail providers, web server logs,
    data-subject rights, the supervisory authority;
  - the heading levels and style (numbered or not, bold lead-ins), so the new section looks native;
  - the "last updated" line.
- **Bring the data inventory up to date** (privacy-and-feedback.md §5). Every fact in the texts comes from it.
- **Check the inventory against the code.** Every period needs a job that enforces it.

## §2 Legal basis per purpose

| Purpose | Typical basis (GDPR Art. 6(1)) |
| --- | --- |
| Providing the connection, checking access, serving requests | (b) contract |
| Call log, daily cap, abuse signals, owner alerts, suspension, notices about new keys and apps | (f) legitimate interest: protecting the material, the service and members' accounts |
| Ratings and topic statistics | (f) legitimate interest: improving the material |
| Consented feedback text | (a) consent, given by approving the exact text |

The owner, or their lawyer, decides. Wherever legitimate interest is used:
- the text tells members they can object, and how;
- the owner keeps a balancing test on file (§6). The text may say that its outcome is available on request.

## §3 Privacy policy section

Add a new section, with a heading at the same level as its neighbours. Place it before the section on
data-subject rights, so it can refer to it. Cover:

- **What it is:** members connect their own AI app, which sends short searches to the site and gets course
  material back. The member's AI writes the answer.
- **Data processed**, grouped as in the inventory:
  - **connection data:** account id, app name or key label and its last characters, created, last used, revoked.
    Keys and tokens are stored only as hashes;
  - **the call log:** time, account and connection, app, tool, result, returned item ids, matched topic ids from
    the site's own topic list, response time, and the network id. Say that the IP address itself isn't stored;
  - **searches:** used only to answer the request, never stored or logged;
  - **feedback:** ratings with a pseudonymous id. Text only after the member approved it, stored without name or
    id, with the day only;
  - **security data:** failed-access counters, suspensions, and **the owner's alert e-mails, which contain the
    member's name, e-mail address and a usage summary**. This one is easy to forget;
  - **notices to the member** about new keys and apps.
- **Purposes and legal bases** (§2), with the right to object.
- **Retention:** one line per row of the inventory, including what happens when an account is deleted.
- **Recipients:** the hosting and e-mail providers already named in the policy. Say that the connector returns
  course material only, never other members' data, community content or orders.
- **The AI provider is not your processor.** The member uses their app under their own agreement with its
  provider. The provider handles the conversation, and the material the site returns, under its own privacy
  terms, possibly outside the EEA. The site can't see those conversations. Ask members not to put other people's
  data, passwords, keys or client data into their questions.
- **Automated decisions:** the daily cap is a technical limit; suspension is decided by a person. There is no
  automated decision with legal effect (GDPR Art. 22).
- **Anonymous text can't be looked up:** consented feedback text is stored without a name, so it can be deleted
  only if the member describes what they wrote.
- **Rights and contact:** refer to the existing rights section and the existing contact.

## §4 Terms section

Use the existing document's defined terms ("Provider", "Participant", "Course") and its style.

- **The service:** a free extra for members (or some of them). It returns course excerpts and links. The member's
  AI writes the answers.
- **Access and changes:** it isn't part of the purchased course. The site decides who gets it (for example, a
  pilot group first), and may change, limit, pause or end it. That isn't a breach, and course access stays as it
  is.
- **The member's own AI app:** used in the member's name, at their own cost, under the provider's terms. The site
  isn't responsible for the app.
- **No warranty:** answers can be wrong, incomplete or outdated. There's no guarantee that projects built with it
  work, or are secure, lawful or fit for business. Checking the results, and what the member builds and runs, is
  the member's responsibility.
- **Limitation of liability, with the mandatory exceptions.** In most EU countries, liability can't be excluded for
  intent, gross negligence, or harm to life, body or health, and consumers keep their statutory rights. Write
  those exceptions in, and cite the local provision if the owner or their lawyer knows it.
- **Usage rules:**
  - personal learning use only; keys and connections are personal and can't be passed on;
  - no bulk or automated downloading, no systematic extraction, no sharing the material;
  - no training AI models on the material, and no building competing products with it;
  - no getting around the limits;
  - daily limits may apply; access may be suspended on suspected misuse, which doesn't affect course access;
  - serious or repeated misuse counts as a serious breach under the existing terms.
- **Copyright:** the existing copyright clause also covers excerpts reached through the connector, and summaries
  the member's AI makes of them.
- **Feedback:** the member lets the site use their ratings and feedback to improve the material, free of charge.
- **Privacy:** a link to the privacy section.

## §5 Member-page privacy box

Short and plain, in the voice the member page uses, and matching the policy. One short paragraph each:
- **What your AI sends us:** short searches. The rest of the conversation stays with your AI provider.
- **What we keep:** the connection, and per call: which tool, what we returned, which topics, and a shortened
  network id (not your IP address). How long. Not your questions.
- **Feedback:** ratings; text only after you approve it, stored without your name. How long.
- **Security:** a daily limit; unusual use alerts the owner, who may suspend connector access (the course itself
  stays available); an e-mail when a new key or app is added.
- **What we never give out:** other members' data, community content, orders.
- **Your part:** don't put names, passwords, keys or client data into questions. A link to the policy section,
  using its anchor.

## §6 Balancing test

**What it is.** When processing rests on legitimate interest, the controller must be able to show that it
weighed its interest against the members' (GDPR Art. 5(2), accountability; recitals 47 and 49). This is done in a
short internal document, kept on file and shown on request, for example to a member or to the data protection
authority. It is never published. Owners often haven't heard of it, so explain it in two sentences before you
draft one.

**Outline:**
1. **The processing covered:** a table of each legitimate-interest processing (data, retention) and the starting
   limits. Name the processing that rests on other bases; the test doesn't cover it.
2. **The legitimate interest:**
   - protecting paid material: machine-readable access makes bulk extraction easier than on the website;
   - security of members' accounts and of the service, against stolen keys or tokens (recital 49 names network
     and information security as a legitimate interest);
   - keeping the service available;
   - improving the material.
   Note where members benefit too.
3. **Necessity:**
   - why per-member data is needed: AI apps call from shared cloud IPs, so IP-based limits don't work;
   - the less intrusive options considered and why each was rejected: no log, aggregates only, storing the query
     text, storing IPs, longer retention;
   - the data-minimisation measures.
4. **Members' interests and reasonable expectations:** who they are; what data (technical, no special categories,
   no conversation content); whether it is expected; possible harms (feeling watched, a false alarm leading to
   suspension, a data breach); severity and likelihood.
5. **Safeguards:** transparency, limited access, a human decision on suspension, purpose limitation, security
   measures, member control (disconnect, revoke, object, notices).
6. **Outcome:** whether the interest prevails, and why.
7. **Handling objections:** within a month, case by case. If the connector can't run without the log, offer to end
   the member's connections and delete their log rows.
8. **Review:** yearly, and whenever features, data, periods or limits change, or access widens.

End with the date and the controller's name. Hand it over as a document the owner can file (for example Word or
PDF), and keep it outside version control and outside the web root.

## §7 Handing over and checking

The owner usually pastes the texts in themselves. Make that a single pass.

**Hand over:**
- **Text ready to paste**, matching the page's editor. Many rich-text editors turn pasted Markdown into headings,
  lists and bold, and one paragraph per line keeps that reliable. Use the heading level the page already uses for
  its sections. Avoid auto-numbered lists if the page doesn't use them.
- **The exact place:** quote the last sentence before the insertion point, and the heading that follows it.
- **Numbered steps for each page**, including:
  - the anchor on the new heading, if the member page links to it;
  - the "last updated" date;
  - what to do if the paste shows raw `#` or `**`: undo, and tell you.
- **Where the member-page box goes**, and where to keep the balancing test.

**Check after the owner says it's done.** Fetch each page live, both the cached version and one that bypasses the
page cache, and check:
- the section sits between the right headings, at the right level;
- a word-by-word diff of the section against the draft. Report the owner's own edits as deliberate, and check that
  they are still accurate;
- the formatting converted (no raw Markdown left), and the links work;
- the anchor exists **on the heading** (not on the paragraph below it), and the member page's link uses it;
- the "last updated" dates changed.

Then tick Phase 10 in the plan.
