# Appify — internationalization & multi-domain (reference)

For taking a single-language app international: a second language in the app AND
a second domain for the web edition. Extracted from the Mászóedzés →
maszoedzes.hu (HU) + climbdiary.com (EN) split, 2026-07.

Decide the **default** first, with the user, and write it in the project handoff
file. "English-first, <local> second" means: English unless there's a strong
signal (the local domain, or a local-language device). That single sentence
drives every default below.

---

## 1. Web: one build, one process PER DOMAIN

**The architecture that works:** ONE build + ONE database, started as N PM2
processes — one per domain — with the locale pinned per process via an env var
(`SITE_LOCALE=hu` / `SITE_LOCALE=en`), each on its own port, nginx routing by
host.

```js
// ecosystem.config.js
{ name: "sitehu", args: "start -H 127.0.0.1 -p 3000",
  env: { SITE_LOCALE: "hu", AUTH_URL: "https://site.hu" } },
{ name: "siteen", args: "start -H 127.0.0.1 -p 3001",
  env: { SITE_LOCALE: "en", AUTH_URL: "https://site.com" } },
```

Then `activeLocale()` is a **synchronous, dependency-free** read of
`process.env.SITE_LOCALE` on the server (and `window.location.hostname` in the
browser). Any module can call it — including plain functions, email builders and
route handlers that have no request context.

**Why not detect the locale from the request host?** Every "smarter" approach
was tried and failed on Next.js App Router:

| Attempt | Why it failed |
| --- | --- |
| `headers()` in the root layout → context/prop | Async; unusable from sync `t()` call sites scattered everywhere |
| React `cache()` holder set in root layout | Works in Server Components, **not** in client-component SSR |
| `AsyncLocalStorage.enterWith()` in root layout | Doesn't propagate to children reliably |
| Any root-layout-based approach | **Killer: a soft navigation (`<Link>`, browser Back) does a PARTIAL RSC render that SKIPS the shared root layout** — so the locale silently reverts to the default. Symptom: the right language on hard load, the wrong one after clicking Back. |

Pinning per process sidesteps all of it: there is no per-request locale to lose.
Cost: one extra process per language (~30–150 MB). Worth it.

**Ops rules that follow from this:**
- ONE `npm run build`, then restart **all** instances — they share `.next`.
- **Env changes need `pm2 restart ecosystem.config.js --update-env`.** Plain
  `pm2 restart <name>` silently reuses the OLD env — you'll debug a fix that
  was never loaded.
- Every process must be **started from the ecosystem file**. A process
  originally started another way (e.g. `pm2 start npm -- start`) crash-loops
  when the config is reloaded, because the launch command doesn't match. If a
  site 502s right after a config change: `pm2 delete <name> && pm2 start
  ecosystem.config.js --only <name>`, then `pm2 save`.
- `npm start` usually hardcodes a port — call the framework binary directly
  (`./node_modules/.bin/next start -p 3001`) for the second instance, or it
  fights the first for the port (EADDRINUSE).
- After restarting, a fresh boot takes seconds — a 502 immediately after a
  restart may just be "not up yet". Re-check before debugging.

---

## 2. THE OAuth trap behind a reverse proxy (pin AUTH_URL)

**This one costs hours and looks like anything but what it is.** Symptom: OAuth
starts fine (the provider's account chooser appears), then after "Sign in" the
browser lands on **`https://localhost:3001/...` — "Safari can't open the page
because it couldn't connect to the server."**

Cause: the two legs of OAuth resolve the base URL **differently**.

| Leg | How the base URL is resolved | Result behind nginx |
| --- | --- | --- |
| Authorize (GET, your own route calling `signIn()`) | Reads the `Host` header | ✅ correct public domain |
| Callback (POST, the library's own handler) | Derived from the **request URL** | ❌ internal `127.0.0.1:<port>` |

nginx forwards `Host` but not `X-Forwarded-Host`, so the library's own handler
sees the internal address. The token exchange then sends
`redirect_uri=https://localhost:3001/...`, which **mismatches** the `redirect_uri`
used at authorize → the provider rejects it → the library redirects to its error
page on `localhost`.

**Fix:** pin `AUTH_URL` (Auth.js v5; `NEXTAUTH_URL` in v4) to each instance's
public origin — trivial in the one-domain-per-process model above. `trustHost:
true` alone does **not** cover the callback leg.

**How to verify without a device** — probe the callback with junk and read the
redirect host (the error code is irrelevant, the HOST is the assertion):

```bash
curl -s -D - -o /dev/null -X POST https://site.com/api/auth/callback/apple \
  -H "Content-Type: application/x-www-form-urlencoded" --data "code=x&state=x" \
  | grep -i '^location'
# BAD:  location: https://localhost:3001/login/error?error=Configuration
# GOOD: location: https://site.com/login/error?error=Configuration
```

Also worth asserting the authorize leg emits the right `redirect_uri`:

```bash
curl -s -I "https://site.com/login/oauth-start?provider=apple" | grep -o 'redirect_uri=[^&]*'
```

**Why it hides:** a device with an existing session short-circuits before the
token exchange, so it only bites genuinely fresh logins — the same population as
App Review. Check it on EVERY domain; adding a second domain re-introduces it.

---

## 3. Multiple sign-in providers: account linking

Symptom: user signs in with Apple, gets bounced back to the login screen, tries
again, loops forever. No error shown to the user. Server log:

```
[auth][error] OAuthAccountNotLinked: Another account already exists with the same e-mail address.
```

Cause: the account already exists from a *different* provider (Google, or the
magic link) with the same email. Auth.js refuses to auto-link by default.

**Fix:** `allowDangerousEmailAccountLinking: true` on the providers.

```ts
Google({ allowDangerousEmailAccountLinking: true }),
Apple({ allowDangerousEmailAccountLinking: true }),
```

The name oversells the risk **for verified-email providers**: Google and Apple
both verify email ownership, and an emailed magic link proves it too. With all
three, one email = one account is exactly the intended behaviour. Do **not** set
it for a provider that does not verify email (some OAuth providers let users set
an arbitrary address) — there it really is an account-takeover vector.

Set this up front on any app offering more than one sign-in method — guideline
4.8 forces Apple alongside Google, so nearly every appified project has ≥2.

---

## 4. Localization leaks — where the old language hides

Translating the UI catalog is the easy 90%. These are the spots that stay in the
original language and are only ever caught by a real end-to-end run:

- **HTML built inside route handlers.** Interstitials like the magic-link
  "signed in ✓ / open in the app" page are often a hardcoded template string in
  a route file, invisible to the i18n catalog. Grep the repo for the old
  language's characters in `.ts`/`.tsx`, not just in JSON.
- **Transactional email SENDER NAME.** The body gets localized; the `sender.name`
  ("Foo App") is set once at provider config and forgotten. It's the first thing
  the user sees in their inbox. (The sender ADDRESS usually can't change —
  ESPs only send from verified addresses — but the display name is free.)
- **Email subject lines** and any plaintext alternative part.
- **Dates, times, weekday/month names, number formats** — every
  `toLocaleDateString`/`Intl` call needs the locale passed explicitly; a
  hardcoded `"hu-HU"` or an omitted locale (server default) is the usual bug.
  Includes chart axis labels and calendar headers.
- **`<html lang>`**, page `<title>`, meta description, `appleWebApp.title`.
- **The app/brand name itself**, if it differs per market — see § 6.
- **Push notification copy**, if any.
- **Error/empty/offline states** — rarely exercised while testing happy paths.

Audit method that actually works: run the whole flow end-to-end in the target
language on a real device (sign up → core loop → email → legal pages), and
screenshot anything in the wrong language.

---

## 5. Cross-domain linking, SEO, and auth on the second domain

- **Legal pages need per-locale routes AND per-locale hosts.** A `legalHref()`
  helper maps page → the right path for the active locale (`/privacy` vs
  `/adatvedelem`), and links stay on the current domain. Getting this wrong
  produces the confusing "English domain, Hungarian text" report.
- **SEO:** `metadataBase` = the instance's own origin; `alternates.languages`
  with both editions + `x-default`; per-instance `robots.txt` and `sitemap.xml`
  (each advertising its own domain, listing that locale's paths, with hreflang
  alternates). The two domains are **language editions**, not duplicates —
  hreflang is what tells Google that.
- **Auth on a new domain is not free.** Register the new origin's callback URL
  with EVERY OAuth provider (Google console, Apple Service ID) before testing,
  and re-run the § 2 curl check on the new host.
- **One session per domain.** Cookies don't cross origins: a user signed in on
  one domain is signed out on the other. Fine for separate markets; call it out
  to the user so it isn't reported as a bug.

---

## 6. Native app: locale-aware, without breaking the auth hand-off

- Device language → locale at first launch (`expo-localization`); an explicit
  in-app switcher preference overrides it and persists (AsyncStorage).
- **Open the WEB LOGIN on the domain matching the app's locale**, so an English
  user isn't dropped onto a foreign-language login page mid-signup. This is
  safe **because the hand-off is domain-agnostic**: the return is to the app's
  own URL scheme (`myapp://auth?code=…`), and the one-time code is redeemed
  against the shared API base. Keep `BASE_URL` (API) fixed; make only the login
  origin locale-aware.
- Region → sensible defaults for locale-shaped domain settings (units,
  grade/measurement systems). Seed **once**, only for accounts that have never
  chosen and have no data yet, behind a persisted flag — never re-derive later
  or you'll flip an existing user's settings under them.
- **App display name per locale:** iOS supports localized bundle names —
  `"locales": { "hu": "./locales/hu.json" }` in app.json with
  `{"CFBundleDisplayName": "..."}`, plus `CFBundleDevelopmentRegion` and
  `CFBundleLocalizations`. This changes the HOME SCREEN name only.
- **Apple's "Sign in with Apple" consent sheet shows the APP STORE CONNECT app
  name, not the bundle name** — so it can read in the wrong language even when
  everything else is right. Not fixable from app code; it follows the ASC
  primary language + localizations (§ 7). Cosmetic — it does not block login.
  Tell the user this rather than chasing it in code.

---

## 7. App Store Connect: the localization-slot trap

**Check this BEFORE writing any listing copy.** A first listing is very often
typed into the **"English (U.S.)" slot in the local language** (it's the default
slot, and nobody changes it). Adding real English copy on top then silently
destroys the original-language listing for its home market.

Correct order:
1. App Information → note the current **Primary Language**.
2. Set Primary Language to the ORIGINAL language.
3. Add a localization for the original language; move the existing copy there,
   with that market's legal URLs.
4. Only now put English copy in the English (U.S.) slot, with the English
   domain's legal URLs.
5. Verify both from the version's localization dropdown, then Save.

Per-localization: name, subtitle, keywords, promo text, description,
screenshots, Privacy Policy URL, Support URL, Marketing URL. **Point each
localization at its own domain's legal pages.**

Keywords are per-localization too — do the ASO work per market; don't translate
the keyword list literally.

---

## 8. Version numbering (ask, don't assume)

The marketing **version** string and the **build number** are different things:

- **Build number** — must increase for every upload; CI should auto-increment
  it (query the store for the latest and add 1). This is what TestFlight
  distinguishes builds by.
- **Version** (`1.1`, `1.2`) — the user-visible marketing version. It only
  needs to change for an actual **App Store release**.

**Do not bump the version string just because you're making a new TestFlight
build** — many TestFlight builds can share one version. Bumping unasked is
annoying and can desync the ASC version record. If a version bump seems needed,
confirm what shipped publicly first.
