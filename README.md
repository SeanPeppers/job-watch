# job-watch

A Claude Code skill that sets up a job watcher on your own computer. Every few minutes it checks the public job boards of the companies you pick (Greenhouse, Lever and Ashby), has Claude score each new post against your resume, writes an application packet for good matches and pings your phone. You read the packet, fix what it flags and submit the application yourself.

## Install

In Claude Code:

```
/plugin marketplace add SeanPeppers/job-watch
/plugin install job-watch@job-watch
```

Then ask Claude something like "set up my job watcher" and give it your resume. It walks you through the rest: your target roles and companies, a trial run, phone pings through the free ntfy app, and keeping the watcher running in the background.

Without the plugin system, copy `skills/job-watch` into `~/.claude/skills/`.

## What you need

- Claude Code, logged in. Scoring uses Haiku and drafting uses Sonnet, so each match counts against your Claude usage. `MAX_PER_RUN` caps how many posts it scores per check.
- Python 3.11 or newer. The watcher uses only the standard library.
- The ntfy app on your phone, if you want pings.

## How it works

`watch.py` reads each board's public API, keeps posts that are new, match your title and location filters and haven't been seen before, then calls `claude -p` with all tools, plugins and user settings turned off, so text in a job post can only influence the answer. Matches at or above `MIN_SCORE` get a packet in `applications/` with a tailored resume, a short cover letter, draft answers, and a list of requirements you don't meet. The packet only uses facts from your resume file.

Your resume, settings and history stay in a folder of your choosing (`~/job-watch` by default), not in the plugin folder, so updates don't touch them.

## Limits

- It only sees companies whose boards you list. LinkedIn, Indeed and Workday aren't covered. Don't point bots at LinkedIn: its terms ban them and accounts get restricted.
- It never submits anything. When it helps you fill a form, it stops before the Submit button.
- Tested on Linux. macOS and Windows steps are included but untested.
- Anyone who knows your ntfy topic can read your pings, so pick a hard-to-guess one.

## License

MIT
