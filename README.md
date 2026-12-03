# job-watch

A Claude Code skill that runs a job watcher on your own computer. It is built for software, security, ML and data jobs, new grad roles and internships, where applying in the first few minutes helps.

Every 2 minutes (less often for a few slow feeds) it reads public job sources: the SimplifyJobs new grad and internship lists, company boards on Greenhouse, Lever, Ashby, Workday, Recruitee and Breezy, the Hacker News Who is Hiring thread, Remote OK and Jobicy. When a new post passes your title and location filters, Claude scores it against your resume. A good score pings your phone with the link right away, and a packet with a tailored resume, a short cover letter and draft answers lands in `applications/` a minute or two later. You read it, fix what it flags, and submit the application yourself.

## Install

In Claude Code:

```
/plugin marketplace add SeanPeppers/job-watch
/plugin install job-watch@job-watch
```

Then ask Claude to "set up my job watcher" and give it your resume. Claude asks for your daily limit, roles, places and companies, runs a trial without pings, sets up phone pings through the free ntfy app, and can keep the watcher running in the background.

Without the plugin system, copy `skills/job-watch` into `~/.claude/skills/`.

## What you need

- Claude Code, logged in. Scoring uses Haiku and drafting uses Sonnet, so both count against your Claude usage. A daily cap (100 scores by default, set during setup) bounds it.
- Python 3.11 or newer. The watcher uses only the standard library.
- The ntfy app on your phone, if you want pings.

## How it works

`watch.py` polls each source on its own schedule and records every post in `state.db`. The first poll of a source only records what is already there, so the watcher scores posts that appear after you start it. When a job appears in two places, such as a Simplify list and the company's own board, Claude scores it once.

Claude runs as `claude -p` with every tool, MCP server, plugin and user setting turned off and no saved session, so a job post can influence only the score and the draft text. Pings carry the score, title, company and link, never text that Claude wrote. Packets use only facts from your resume file and end with a list of requirements that your resume doesn't meet.

Requests go out with a named user agent, at most one at a time per host, with explicit timeouts. A 429 gets one retry after the server's requested wait, then that host rests for 30 minutes or longer. Every request is logged to `requests.log`.

Your resume, settings and history stay in a workspace folder (`~/job-watch` by default) outside the plugin, so updates don't touch them. They leave your computer only as the prompts sent to Claude and the pings sent to ntfy.

## Limits

- It doesn't read LinkedIn or Indeed. Their terms ban bots and accounts get restricted, so the watcher never fetches pages from either site.
- Company boards cover only the companies that you list. The Simplify lists cover many companies at once but update a few minutes to hours after the company board does.
- The Remote OK free feed runs about a day behind.
- It never submits anything. When Claude helps you fill a form, it stops before the Submit button.
- Tested on Linux. The macOS and Windows steps are untested.
- Anyone who knows your ntfy topic can read your pings. Pick a hard-to-guess topic, or use an ntfy access token or your own ntfy server.

## Contributing

Bug reports, new sources and fixes are welcome. Read [CONTRIBUTING.md](CONTRIBUTING.md) first; it applies to people and to AI coding agents.

## License

MIT. See [LICENSE](LICENSE).
