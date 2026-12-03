# Changelog

## 0.2.0

- New sources: SimplifyJobs-format GitHub lists, Workday, Recruitee, Breezy, Hacker News Who is Hiring, Remote OK and Jobicy, alongside Greenhouse, Lever and Ashby. Sources live in `sources.py`.
- A post counts as new the first time the watcher sees it, instead of by posted date. The first poll of each source records what is there without scoring it.
- Polls every 2 minutes by default (`every_min`), in parallel, with slower minimums for sources that update slowly or ask for fewer requests.
- The phone ping goes out right after scoring; the packet follows with a second ping.
- A job listed in more than one place is scored once.
- Daily cap on Claude scoring calls (`daily_cap`, default 100), and a post is dropped after 3 failed Claude attempts.
- Rate limits: per-host pacing, one retry on 429 then a host cooldown, backoff on network errors and 5xx, a one-time ping for dead boards, ETags for large files, and a request log. `--retry` clears dead boards and cooldowns.
- Daily heartbeat ping with counts and the median detection delay, and a ping after 3 failed Claude calls in a row.
- `--trial N` replaces the manual trial and writes to `trial/` with pings off.
- ntfy access tokens (`NTFY_TOKEN`), and the systemd unit reads its settings from a chmod 600 env file.
- State moved from `seen.txt` to `state.db`. Old workspaces keep working; `boards` is still read as `sources`.

## 0.1.0

- First release: Greenhouse, Lever and Ashby boards, Claude scoring and drafting, ntfy pings.
