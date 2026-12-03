# job-watch v0.2 plan

Goal: catch tech jobs (software engineering, new grad, internships, cybersecurity, ML/data) within 5 to 10 minutes of posting, from as many legitimate sources as possible, without wasting Claude usage or getting blocked.

Status 2026-12-03: v0.2 built and tested (offline tests pass, one live poll per source passed). Email alerts not built yet. Where the build differs from this plan, "As built" at the end wins.

## 1. Speed: detect within minutes

Speed is the top priority, because early applicants in CS get read first.

- **New means "first time we saw it", not "posted date inside a window".** Keep a set of every job id seen per source. On the first run, record everything as seen without scoring it (the baseline). After that, anything not in the set is new. This works for sources with no timestamp (Workday shows only "Posted Today", Rippling shows nothing) and removes the missed-post problem after the laptop sleeps. The posted date is still used as a sanity filter: drop anything older than 7 days when it first appears.
- **Poll fast sources every 1 to 2 minutes.** ATS boards (Greenhouse, Lever, Ashby, SmartRecruiters, Workable, Recruitee, Breezy, Workday page 1) cost one small GET each. Fetch them in parallel with a thread pool (8 workers), so 200 boards finish in well under a minute.
- **Ping before drafting.** Order per new job: cheap filters, then a Haiku score (about 10 s), then an immediate ping with a link to apply. The Sonnet packet is written afterwards and a second ping says it is ready. The user can start applying while the draft is written.
- **Per-source intervals in config.** ATS boards: 1 to 2 min. Simplify lists: 5 min with ETag (its bot updates the file in batches). HN Who's Hiring: 15 min during the first week of the month. Email alerts: 5 min. Sources whose terms ask for less (Remotive, 4 times a day) get that.
- **Measure it.** Log `first_seen - posted_at` for sources with real timestamps, and report the median in the daily heartbeat, so we know the actual detection delay.

## 2. Sources

Every source becomes one small `parse_<source>()` function that returns the same job dict (id, source, company, title, locations, url, posted_at or None, text). Same stdlib-only rule.

| Tier | Source | Access | Notes |
|---|---|---|---|
| 1, no key | Greenhouse, Lever (+EU host), Ashby | public JSON | existing; fix Ashby `workplaceType`, Lever `allLocations`, Ashby `secondaryLocations` |
| 1 | SimplifyJobs New-Grad and Internships, vanshb03 lists | raw GitHub JSON, 12 MB, ETag | best single source for new grad and intern; filter `active && is_visible`, categories Software and AI/ML/Data; has `sponsorship` and `degrees` fields for free prefiltering |
| 1 | Workday career sites | public `cxs` POST, page 1, limit 20 | per-company tenant, wd number and site in config; NVIDIA confirmed working |
| 1 | SmartRecruiters, Workable, Recruitee, Breezy | public JSON per company | `releasedDate` / `published_at` / `published_date` |
| 1 | HN Who is Hiring | Algolia API, monthly thread | free text; regex prefilter then Haiku extraction, only on matching comments |
| 1 | RemoteOK, Jobicy, Himalayas | public JSON | terms require a link back; packets keep the source link |
| 2, free key | USAJOBS | key in env var | federal cybersecurity roles |
| 2, free key | Adzuna | key in env var | aggregator that covers many Indeed-style listings |
| 3, opt-in | LinkedIn and Indeed job-alert emails | IMAP, user's own inbox, read-only | the legal way to get LinkedIn and Indeed; latency depends on the alert setting ("instant" where offered) |
| 3, opt-in, paid | SerpApi Google Jobs | key in env var | covers LinkedIn and Indeed postings indirectly |
| No | Scraping LinkedIn or Indeed, JobSpy | | LinkedIn User Agreement 8.2 bans bots, robots.txt disallows `/jobs-guest/`, JobSpy needs proxies and pandas; risks the user's account and IP |
| No | Remotive, speedyapply | | Remotive terms: 4 polls a day and 24 h delay; speedyapply is markdown only and duplicates Simplify |

**Company discovery.** No global index exists for per-company ATS boards. The Simplify lists carry each job's apply URL, so the watcher can read those hosts (`job-boards.greenhouse.io/x`, `jobs.lever.co/x`, `*.myworkdayjobs.com/...`) and offer to add those companies' boards directly. That builds a large board list of companies that hire new grads, and the direct board is usually faster than waiting for the list to update.

**Tech focus.** Setup offers presets for title keywords: software, security, ML/data, new grad and intern. Rule-based filters (title, location, degree, sponsorship, seniority) run before any Claude call.

## 3. Duplicates

The same job shows up on Simplify, the company board and Adzuna. Score it once.

- Key 1: the apply URL, normalized (lowercase host, no query string or tracking params, no trailing slash).
- Key 2: normalized company + title + first location (lowercase, punctuation stripped, "Sr." to "senior" and similar).
- A job matching either key of a known job is a duplicate. Its extra URL is attached to the original record and nothing is scored.
- Dedupe inside each fetch batch too, before scoring.

## 4. Rate limits and backoff (per api-integration-discipline)

- **Per-host pacing.** A minimum gap between requests to the same host (default 1 s) plus the per-source interval. A full sliding-window limiter isn't needed at one request per board per poll; a per-host "next allowed time" does the same job in a few lines.
- **429:** honor `Retry-After` up to 5 minutes; with no header wait 30 to 60 s with jitter; retry once. A second 429 puts that host in cooldown (30 min, doubling to 4 h) saved in state, and the rest keep running.
- **5xx and timeouts:** cooldown for that board, 5 min doubling to 2 h, reset on success.
- **404 or other 4xx:** mark the board dead, ping the user once ("board x looks wrong"), and stop polling it.
- **Conditional requests:** ETag / If-None-Match for Simplify and any feed that sends one.
- **Log every request** (host, status, bytes, ms) to `requests.log`, rotated daily.

## 5. Claude usage limits

- **Daily cap, asked at setup.** `DAILY_CAP`, default 100 scoring calls a day. Drafts only happen for matches, so they are a small share. When the cap is hit, new jobs wait in a queue (best match first by rule-based priority), one ping says the cap was hit, and the queue resumes at midnight.
- **Retry cap.** A job whose scoring or drafting fails 3 times is marked failed and skipped.
- **Crash safety.** State records each step (scored, pinged, drafted) as it finishes, so a crash never repeats a paid call or a ping.
- **Validate output.** Score must be an integer 0 to 100; anything else counts as a failed attempt.

## 6. Reliability

- `state.json` replaces `seen.txt` (migrate on first run), written atomically (temp file then rename).
- Each record is validated on its own; a malformed job is logged and skipped instead of crashing the loop.
- **Heartbeat.** One daily ping: jobs seen, scored, matched, median detection delay, errors. An immediate ping after 3 failed Claude calls in a row (usually a logout), so silence never means "broken".

## 7. Security

- Job text, packets and `matches.md` are all untrusted. SKILL.md says so for the finish-an-application flow, since a post could plant instructions in its packet.
- Pings carry only fixed fields (score, title, company, link), never model-written text, so an injected post can't leak resume details to the public ntfy topic. SKILL.md offers an ntfy access token or a self-hosted server for privacy.
- `--no-session-persistence` on headless calls, so resume and job text aren't saved to Claude's session history.
- IMAP and API keys only from environment variables, read-only mailbox access, never logged. Only mail from known alert senders is parsed.
- The trial run uses a separate folder, so cleanup never deletes real packets.
- Escape `%` when writing the systemd unit.
- Supply chain: tagged releases and a CHANGELOG; README tells users to install a tag; the repo owner keeps 2FA on.

## 8. Build order and agents

1. Core refactor (one agent, me): state.json, first-seen detection, dedupe, daily cap, retry cap, backoff, parallel fetch, ping-before-draft, heartbeat, security fixes. Everything else plugs into this.
2. Sources in parallel (3 agents, each owning its own parser functions and tests, no shared edits): (a) Simplify + vanshb03 + company discovery; (b) Workday + SmartRecruiters + Workable + Recruitee + Breezy; (c) HN + RemoteOK + Jobicy + Himalayas + USAJOBS + Adzuna. I merge.
3. Opt-in email alerts (one agent), after the core is stable.
4. SKILL.md and README rewrite for the new setup questions (daily cap, presets, sources, opt-ins).
5. Review: Codex read-only review again, then one live smoke run per source (one request each).

Tests: one fixture per parser from a real response (trimmed), plus tests for dedupe, daily cap, retry cap, 429 handling and first-seen baseline.

## Decisions (2026-12-03)

- Email alerts for LinkedIn and Indeed: yes, only if everything stays on the user's machine. Waiting on one sample alert email from each to write the parsers. Alert text still goes to Claude for scoring, and the app password lives in a chmod 600 env file.
- SerpApi: no.
- Default poll: every 2 minutes; up to 5 is fine.

## As built

- State is sqlite (`state.db`), not `state.json`. v0.1 workspaces need no migration: the first poll is a baseline anyway.
- Dedupe: strong keys (source job id, ATS job id from the apply URL) match anywhere. Weak keys (cleaned URL with the query kept, company + title + first location) match only across different sources, because one board can list the same title in the same city twice as two real openings.
- Sources skipped: SmartRecruiters (robots.txt disallows all agents), Workable (public job URL unverified, date is day-only), Himalayas (pubDate is a last-updated time), USAJOBS (needs the user's email in the User-Agent), Adzuna (attribution logo rules), SerpApi (user said no).
- Remote OK's free feed lags about 24 h, and its terms require a link back that names Remote OK; packets keep the original link. Jobicy is polled at most hourly.
- A poll with more than 50 new matching posts is recorded as a baseline instead of being scored (board resets, first Simplify fetch after a long gap).
- Host gap is 0.5 s; `requests.log` rotates at 5 MB instead of daily.
