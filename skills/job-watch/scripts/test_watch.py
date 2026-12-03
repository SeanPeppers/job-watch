"""Offline check of parsing and filters: python3 test_watch.py"""

import json
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import TestCase

import watch

now = datetime.now(timezone.utc)
cfg = {
    "title_include": ["developer"],
    "title_exclude": ["senior"],
    "locations": ["remote"],
}
job = {"title": "Developer", "location": "Remote", "posted": now - timedelta(minutes=3)}
limit = timedelta(minutes=watch.MAX_AGE_MIN)
assert watch.wanted(job, cfg, now)
assert watch.wanted(job | {"posted": now - limit}, cfg, now)
assert not watch.wanted(job | {"posted": now - limit - timedelta(seconds=1)}, cfg, now)
assert not watch.wanted(job | {"title": "Senior Developer"}, cfg, now)
assert not watch.wanted(job | {"title": "Developers Advocate"}, cfg, now)
assert not watch.wanted(job | {"location": "London"}, cfg, now)
assert not watch.wanted(job | {"location": ""}, cfg, now)

stamp = "2026-01-02T03:04:05+00:00"
green = {"title": "A", "location": {"name": "Remote"}, "absolute_url": "u"}
(parsed,) = watch.parse(
    "greenhouse",
    {
        "jobs": [
            green | {"first_published": stamp, "content": "&lt;p&gt;Hi&lt;/p&gt;"},
            green,
        ]
    },
)
assert parsed["text"].strip() == "Hi"
(parsed,) = watch.parse(
    "lever", [{"text": "A", "categories": {}, "hostedUrl": "u", "createdAt": 0}]
)
assert parsed["location"] == "" and parsed["posted"].year == 1970
ashby = {"title": "A", "jobUrl": "u", "publishedAt": stamp}
(parsed,) = watch.parse(
    "ashby", {"jobs": [ashby | {"isRemote": True}, ashby | {"isListed": False}]}
)
assert "Remote" in parsed["location"]
assert not list(watch.parse("greenhouse", {"jobs": []}))
with TestCase().assertRaises(KeyError):  # check_once skips a malformed board
    list(watch.parse("ashby", {}))


def ping_down(*_):
    raise OSError("ntfy down")


with tempfile.TemporaryDirectory() as tmp:
    watch.HERE = Path(tmp)
    (watch.HERE / "config.json").write_text(
        json.dumps(cfg | {"boards": {"lever": ["x"]}})
    )
    (watch.HERE / "master-resume.md").write_text("resume")
    watch.fetch = lambda *_: [job | {"url": "https://example.com/1"}]
    watch.score = lambda *_: {"score": 99, "reason": "fits"}
    watch.prepare = lambda *_: watch.HERE / "packet.md"
    watch.notify = ping_down
    watch.check_once()
    assert (watch.HERE / "seen.txt").read_text().split() == ["https://example.com/1"]
print("ok")
