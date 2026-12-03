"""Offline checks for sources and the watcher core: python3 test_watch.py

Fixtures are trimmed copies of real API responses from December 2026.
"""

import email.message
import email.utils
import json
import tempfile
import urllib.error
from datetime import datetime, timedelta, timezone
from pathlib import Path

import sources
import watch

NOW = datetime.now(timezone.utc)
CFG = {
    "title_include": ["software engineer", "security"],
    "title_exclude": ["senior"],
    "locations": ["remote", "new york"],
    "sources": {
        "greenhouse": ["stripe"],
        "simplify": ["SimplifyJobs/New-Grad-Positions"],
    },
    "daily_cap": 100,
    "min_score": 70,
    "every_min": 2,
}

GH = {
    "jobs": [
        {
            "id": 8172510,
            "title": "Abuse Investigator",
            "absolute_url": "https://stripe.com/jobs/search?gh_jid=8172510",
            "first_published": "2026-09-09T10:50:29-04:00",
            "company_name": "Stripe",
            "location": {"name": "Seattle, San Francisco, New York City"},
        },
        {"id": 1, "title": "No url"},
    ]
}
LEVER = [
    {
        "id": "6ed76ce8-4156-4b60-b120-403538bd66cd",
        "text": "Administrative Business Partner",
        "hostedUrl": "https://jobs.lever.co/palantir/6ed76ce8-4156-4b60-b120-403538bd66cd",
        "createdAt": 1786469891368,
        "workplaceType": "hybrid",
        "categories": {
            "location": "Singapore, Singapore",
            "allLocations": ["Singapore, Singapore"],
        },
        "descriptionPlain": "A World-Changing Company",
    }
]
ASHBY = {
    "jobs": [
        {
            "id": "34413f8d-26bf-4bbc-8ade-eb309a0e2245",
            "title": " Software Engineer, Security, Cloud",
            "jobUrl": "https://jobs.ashbyhq.com/ramp/34413f8d-26bf-4bbc-8ade-eb309a0e2245",
            "publishedAt": "2026-04-07T17:12:35.753+00:00",
            "workplaceType": "Hybrid",
            "isRemote": True,
            "location": "New York, NY (HQ)",
            "secondaryLocations": [{"location": "Remote (US)"}],
        },
        {"id": "x", "title": "Hidden", "jobUrl": "https://x", "isListed": False},
    ]
}
SIMPLIFY = [
    {
        "category": "Software",
        "company_name": "Microsoft",
        "id": "dbb07a3f-5d8e-4780-a9d1-5ba224ebc7de",
        "title": "Software Engineer - Red Team",
        "active": True,
        "date_posted": 1796265600,
        "url": "https://apply.careers.microsoft.com/careers/job/1970393557045558",
        "locations": ["Redmond, WA"],
        "is_visible": True,
        "sponsorship": "Other",
        "degrees": ["Bachelor's"],
    },
    {
        "id": "old",
        "company_name": "A",
        "title": "B",
        "url": "https://a.com/j/1",
        "active": False,
    },
]
WORKDAY = {
    "total": 2000,
    "jobPostings": [
        {
            "title": "Senior Software Platform Safety Architect - Autonomous Vehicles",
            "externalPath": "/job/US-CA-Santa-Clara/Lead-Safety-Architect---Autonomous-Vehicles_JR2014137",
            "locationsText": "6 Locations",
            "postedOn": "Posted Today",
        },
        {
            "title": "Senior Failure Analysis Engineer, Optical Fault Isolation",
            "externalPath": "/job/US-CA-Santa-Clara/Senior-Failure-Analysis-Engineer--Optical-Fault-Isolation_JR2020050",
            "locationsText": "US, CA, Santa Clara",
            "postedOn": "Posted 3 Days Ago",
        },
    ],
}
HN_STORY = {
    "hits": [
        {
            "objectID": "50716605",
            "title": "Ask HN: Who wants to be hired? (December 2026)",
        },
        {"objectID": "50716606", "title": "Ask HN: Who is hiring? (December 2026)"},
    ]
}
HN_COMMENTS = {
    "hits": [
        {
            "objectID": "50741134",
            "parent_id": 50716606,
            "created_at": "2026-12-03T05:30:38Z",
            "comment_text": "ArtCraft | Senior Backend Engineers | SF (Onsite) | "
            '<a href="https://getartcraft.com" rel="nofollow">https://getartcraft.com</a>'
            "<p>Let&#x27;s kill the rent-seeking hyperscalers.",
        },
        {
            "objectID": "50741200",
            "parent_id": 50741134,
            "comment_text": "Is this remote?",
        },
        {"objectID": "50741300", "parent_id": 50716606, "comment_text": None},
    ]
}
REMOTEOK = [
    {"last_updated": 1796277621, "legal": "API Terms of Service: ..."},
    {
        "id": "1138442",
        "epoch": 1796187659,
        "company": "Ontrac Solutions",
        "position": "Senior Full Stack Software Engineer â\u0080\u0093 Java & GCP",
        "description": "<p><span>ABOUT ONTRAC SOLUTIONS</span></p>",
        "location": "US Only",
        "url": "https://remoteOK.com/remote-jobs/remote-senior-full-stack-1138442",
    },
    {"id": "1138441", "epoch": 1796186465, "company": "Genesis"},
]
JOBICY = {
    "jobs": [
        {
            "id": 165514,
            "url": "https://jobicy.com/jobs/165514-customer-data-analyst",
            "jobTitle": "Customer Data Analyst",
            "companyName": "Fieldguide",
            "jobGeo": "Canada,  USA",
            "jobDescription": "<h3><strong>About Us</strong></h3>\n<p>Fieldguide is ...</p>",
            "pubDate": "2026-12-02T15:21:33+00:00",
        },
        {"id": 165513, "url": "https://jobicy.com/jobs/165513-x", "jobTitle": "X"},
    ]
}


RECRUITEE = {
    "offers": [
        {
            "id": 2821648,
            "title": "Reporting Agent (France)",
            "careers_url": "https://careers.bunq.com/o/reporting-agent-france-3",
            "published_at": "2026-11-10 07:45:05 UTC",
            "remote": True,
            "location": "Remote job",
            "locations": [{"name": "Paris", "country": "France"}],
            "description": "<p>Our users trust bunq to keep their money safe.</p>",
        },
        {
            "id": 2832667,
            "title": "(Senior) Copywriter",
            "company_name": "bunq",
            "careers_url": "https://careers.bunq.com/o/senior-copywriter-1",
            "published_at": "2026-11-18 16:23:32 UTC",
            "remote": False,
            "locations": [{"name": "Amsterdam", "country": "Netherlands"}],
            "description": "<p>At bunq</p>",
        },
    ]
}
BREEZY = [
    {
        "id": "088ac6d52139",
        "name": "Open Position",
        "url": "https://breezy.breezy.hr/p/088ac6d52139-open-position",
        "published_date": "2023-04-06T01:32:13.932Z",
        "location": {"city": "New York", "name": "New York, NY"},
        "company": {"name": "MS Breezy Trial", "friendly_id": "breezy"},
        "locations": [],
    },
    {"id": "bad", "name": "x", "url": "https://x", "company": None},
]


def fake_get(routes):
    def get(url, data=None, headers=None, cache=False):
        return json.dumps(routes[url]).encode()

    return get


def raises(error, call, why):
    """Assert that call() raises error."""
    try:
        call()
    except error:
        return
    raise AssertionError(why)


def utc(*args):
    return datetime(*args, tzinfo=timezone.utc)


def make_job(n, title="Software Engineer", place="Remote", company="Acme", url=None):
    return {
        "id": f"gh:{n}",
        "company": company,
        "title": title,
        "locations": [place],
        "url": url or f"https://boards.greenhouse.io/acme/jobs/{n}",
        "posted": NOW - timedelta(minutes=3),
        "text": "x" * 400,
    }


# ---------- sources ----------


def test_sources():
    gh_list = "https://boards-api.greenhouse.io/v1/boards/stripe/jobs"
    (job,) = sources.greenhouse("stripe", fake_get({gh_list: GH}))
    assert job["id"] == "gh:8172510" and job["company"] == "Stripe"
    assert job["posted"] == utc(2026, 9, 9, 14, 50, 29)
    assert job["detail"] == gh_list + "/8172510"

    (job,) = sources.lever(
        "palantir",
        fake_get({"https://api.lever.co/v0/postings/palantir?mode=json": LEVER}),
    )
    assert job["locations"] == ["Singapore, Singapore"]  # hybrid adds no "Remote"
    assert job["posted"].year == 2026 and "World-Changing" in job["text"]

    (job,) = sources.ashby(
        "ramp", fake_get({"https://api.ashbyhq.com/posting-api/job-board/ramp": ASHBY})
    )
    assert job["title"] == "Software Engineer, Security, Cloud"
    assert job["locations"] == ["New York, NY (HQ)", "Remote (US)"]  # isRemote lies

    url = "https://raw.githubusercontent.com/x/y/dev/.github/scripts/listings.json"
    rows = sources.simplify("x/y", fake_get({url: SIMPLIFY}))
    assert [r["closed"] for r in rows] == [False, True]
    assert (
        "Degrees: Bachelor's" in rows[0]["text"]
        and "Sponsorship: Other" in rows[0]["text"]
    )

    calls = []

    def wd_get(url, data=None, headers=None, cache=False):
        calls.append(json.loads(data))
        return json.dumps(WORKDAY).encode()

    (job,) = sources.workday(
        "https://nvidia.wd5.myworkdayjobs.com/NVIDIAExternalCareerSite", wd_get
    )
    assert len(calls) == 1  # an old post on page 1 means later pages are older
    assert job["id"] == "wd:nvidia:JR2014137" and job["locations"] is None
    assert job["url"].startswith(
        "https://nvidia.wd5.myworkdayjobs.com/NVIDIAExternalCareerSite/job/"
    )

    comments = sources.HN_API + "?tags=comment,story_50716606&hitsPerPage=100"
    (job,) = sources.hn(
        "all", fake_get({sources.HN_STORIES: HN_STORY, comments: HN_COMMENTS})
    )
    assert job["company"] == "ArtCraft" and job["posted"] == utc(2026, 12, 3, 5, 30, 38)
    assert "Let's kill" in job["text"]

    (job,) = sources.remoteok("all", fake_get({sources.REMOTEOK: REMOTEOK}))
    assert job["title"] == "Senior Full Stack Software Engineer – Java & GCP"
    assert (
        job["locations"] == ["US Only", "Remote"]
        and job["text"] == "ABOUT ONTRAC SOLUTIONS"
    )

    (job,) = sources.jobicy("all", fake_get({sources.JOBICY: JOBICY}))
    assert job["locations"] == ["Canada", "USA", "Remote"]

    jobs = sources.recruitee(
        "bunq", fake_get({"https://bunq.recruitee.com/api/offers/": RECRUITEE})
    )
    assert [j["id"] for j in jobs] == ["recruitee:2832667", "recruitee:2821648"]
    assert jobs[0]["posted"] == utc(2026, 11, 18, 16, 23, 32)
    assert jobs[1]["locations"] == ["Paris, France", "Remote"]
    assert jobs[1]["company"] == "bunq" and "money safe" in jobs[1]["text"]

    (job,) = sources.breezy(
        "breezy", fake_get({"https://breezy.breezy.hr/json": BREEZY})
    )
    assert job["locations"] == ["New York, NY"] and job["company"] == "MS Breezy Trial"

    def unchanged(url, data=None, headers=None, cache=False):
        return None

    for name in ("simplify", "remoteok", "jobicy", "recruitee", "breezy"):
        assert sources.FETCH[name]("x/y", unchanged) is None
    assert (
        sources.detail({"url": "https://www.linkedin.com/jobs/view/1"}, unchanged) == ""
    )


# ---------- filters and duplicates ----------


def test_wanted():
    job = make_job(1)
    assert watch.wanted(job, CFG, NOW)
    assert not watch.wanted(job | {"title": "Senior Software Engineer"}, CFG, NOW)
    assert not watch.wanted(job | {"title": "Securityholder Relations"}, CFG, NOW)
    assert not watch.wanted(job | {"locations": ["London"]}, CFG, NOW)
    assert watch.wanted(
        job | {"locations": None}, CFG, NOW
    )  # Claude judges "6 Locations"
    assert not watch.wanted(job | {"closed": True}, CFG, NOW)
    assert not watch.wanted(job | {"posted": NOW - timedelta(days=4)}, CFG, NOW)
    assert watch.wanted(job | {"posted": None}, CFG, NOW)


def test_dedupe_keys():
    stripe = "https://stripe.com/jobs/search?gh_jid=8172510"
    assert watch.ats_key(stripe) == "gh:8172510"
    assert watch.ats_key(stripe + "&utm_source=simplify") == "gh:8172510"
    # the query names the job, so two postings on one path stay apart
    assert watch.norm_url(stripe) != watch.norm_url(
        stripe.replace("8172510", "8172511")
    )
    assert watch.norm_url(
        "https://www.a.com/jobs/1/?utm_source=x&ref=y"
    ) == watch.norm_url("https://a.com/jobs/1")
    assert watch.norm_url("https://a.com/careers") is None
    wd = "https://nvidia.wd5.myworkdayjobs.com/Site/job/US-CA/Engineer_JR2014137"
    assert watch.ats_key(wd) == "wd:nvidia:JR2014137"


# ---------- core, against a temporary state folder ----------


class Harness:
    """Run the watcher in a temp folder with fake boards, Claude and pings."""

    def __init__(self, tmp, cfg=CFG):
        watch.HERE = Path(tmp)
        (watch.HERE / "config.json").write_text(json.dumps(cfg))
        (watch.HERE / "master-resume.md").write_text("resume")
        self.boards = {"greenhouse": [], "simplify": []}
        self.pings = []
        self.scored = []
        self.fail_score = False
        for name in self.boards:
            sources.FETCH[name] = lambda entry, get, name=name: list(self.boards[name])
        watch.score = self.score
        watch.prepare = lambda job, resume, cfg, folder: watch.HERE / "packet.md"
        watch.notify = lambda title, body, url="", priority=3: self.pings.append(title)

    def score(self, job, resume, cfg):
        self.scored.append(job["id"])
        if self.fail_score:
            raise ValueError("bad output")
        return 90, "fits"

    def run(self):
        watch.check_once(force=True)

    def statuses(self):
        db = watch.open_db()
        rows = dict(db.execute("SELECT item, status FROM items"))
        db.close()
        return rows


def test_baseline_dedupe_and_ping_order():
    with tempfile.TemporaryDirectory() as tmp:
        h = Harness(tmp)
        h.boards["greenhouse"] = [make_job(1)]
        h.run()
        assert h.scored == [] and h.statuses() == {"greenhouse:stripe|gh:1": "baseline"}

        stripe = "https://stripe.com/jobs/search?gh_jid=2"
        h.boards["greenhouse"] = [make_job(1), make_job(2, url=stripe)]
        h.run()
        assert h.scored == ["gh:2"]
        assert h.pings == [
            "90: Software Engineer at Acme",
            "Packet ready: Software Engineer",
        ]

        row = {
            "category": "Software",
            "company_name": "Acme",
            "id": "s2",
            "title": "Software Engineer",
            "active": True,
            "is_visible": True,
            "date_posted": int(NOW.timestamp()),
            "url": stripe + "&utm_source=Simplify",
            "locations": ["Remote"],
        }
        simplify_job = sources.simplify(
            "x",
            fake_get(
                {
                    "https://raw.githubusercontent.com/x/dev/.github/scripts/listings.json": [
                        row
                    ]
                }
            ),
        )
        # Simplify was empty on the first run, which still counts as its baseline
        h.boards["simplify"] = simplify_job
        h.run()
        assert (
            h.statuses()["simplify:SimplifyJobs/New-Grad-Positions|simplify:s2"]
            == "dup"
        )
        assert h.scored == ["gh:2"]

        # same title and place on one board are two real openings, not a duplicate
        twin = make_job(3, url="https://boards.greenhouse.io/acme/jobs/3")
        h.boards["greenhouse"] += [
            twin,
            make_job(4, url="https://boards.greenhouse.io/acme/jobs/4"),
        ]
        h.run()
        assert h.scored == ["gh:2", "gh:4", "gh:3"] or h.scored == [
            "gh:2",
            "gh:3",
            "gh:4",
        ]


def test_flood_is_not_scored():
    with tempfile.TemporaryDirectory() as tmp:
        h = Harness(tmp)
        h.boards["greenhouse"] = [make_job(0)]
        h.run()
        h.boards["greenhouse"] = [make_job(n) for n in range(watch.FLOOD + 2)]
        h.run()
        assert h.scored == []


def test_daily_cap():
    with tempfile.TemporaryDirectory() as tmp:
        h = Harness(tmp, CFG | {"daily_cap": 1})
        h.boards["greenhouse"] = [make_job(0)]
        h.run()
        h.boards["greenhouse"] = [make_job(n) for n in range(3)]
        h.run()
        h.run()
        assert len(h.scored) == 1
        assert h.pings.count("job-watch: daily cap reached") == 1
        assert list(h.statuses().values()).count("new") == 1


def test_retry_cap_counts_before_paying():
    with tempfile.TemporaryDirectory() as tmp:
        h = Harness(tmp)
        h.boards["greenhouse"] = [make_job(0)]
        h.run()
        h.boards["greenhouse"] = [make_job(0), make_job(1)]
        h.fail_score = True
        for _ in range(watch.MAX_ATTEMPTS + 1):
            h.run()
        assert h.scored == ["gh:1"] * watch.MAX_ATTEMPTS
        assert h.statuses()["greenhouse:stripe|gh:1"] == "failed"
        assert h.pings.count("job-watch: Claude calls are failing") == 1


def test_lost_ping_keeps_state():
    with tempfile.TemporaryDirectory() as tmp:
        h = Harness(tmp)

        def down(*args, **kwargs):
            raise OSError("ntfy down")

        watch.notify = down
        h.boards["greenhouse"] = [make_job(0)]
        h.run()
        h.boards["greenhouse"] = [make_job(0), make_job(1)]
        h.run()
        assert h.statuses()["greenhouse:stripe|gh:1"] == "done"


# ---------- HTTP ----------


def test_http_errors():
    watch.HOST_GAP = 0
    with tempfile.TemporaryDirectory() as tmp:
        watch.HERE = Path(tmp)
        codes = []

        def urlopen(request, timeout):
            code = codes.pop(0)
            headers = email.message.Message()
            headers["Retry-After"] = "0"
            raise urllib.error.HTTPError(request.full_url, code, "x", headers, None)

        watch.urllib.request.urlopen = urlopen
        codes[:] = [429, 429]
        raises(
            watch.Throttled,
            lambda: watch.get("https://a.example/jobs"),
            "second 429 must stop",
        )
        assert codes == [] and watch.host_until["a.example"] > 0
        raises(
            watch.Cooling,
            lambda: watch.get("https://a.example/other"),
            "a cooling host must not be asked",
        )
        codes[:] = [404]
        raises(
            watch.Gone,
            lambda: watch.get("https://b.example/jobs"),
            "404 means the board is gone",
        )
        codes[:] = [304]
        assert watch.get("https://c.example/feed", cache=True) is None
        assert len((watch.HERE / "requests.log").read_text().splitlines()) == 4

    soon = email.message.Message()
    soon["Retry-After"] = email.utils.format_datetime(
        datetime.now(timezone.utc) + timedelta(seconds=60), usegmt=True
    )
    assert 50 < watch.retry_delay(soon) <= 60
    soon.replace_header("Retry-After", "7200")
    assert (
        watch.retry_delay(soon) == 7200
    )  # too long to sleep; get() cools the host that long


class Reply:
    """A urlopen result carrying an ETag."""

    def __init__(self):
        self.headers = {"ETag": '"v1"'}

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return b'{"not": "a list"}'


def test_etag_kept_only_after_a_good_parse():
    watch.HOST_GAP = 0

    def urlopen(request, timeout):
        return Reply()

    watch.urllib.request.urlopen = urlopen
    sources.FETCH["simplify"] = sources.simplify  # the Harness swapped in a fake
    with tempfile.TemporaryDirectory() as tmp:
        watch.HERE = Path(tmp)
        _, _, error, seen = watch.fetch_one(("simplify", "x/y", "simplify:x/y"))
        assert isinstance(error, TypeError) and seen == {}


def test_untrusted_links_stay_public():
    for url in (
        "http://127.0.0.1/admin",
        "https://10.0.0.5/jobs",
        "http://[::1]/",
        "file:///etc/passwd",
        "https://www.linkedin.com/jobs/view/1",
    ):
        assert not sources.fetchable(url), url
    raises(
        TypeError,
        lambda: list(sources.records({"jobs": []}, dict, "x")),
        "an object instead of a list must raise",
    )


if __name__ == "__main__":
    test_sources()
    test_wanted()
    test_dedupe_keys()
    test_baseline_dedupe_and_ping_order()
    test_flood_is_not_scored()
    test_daily_cap()
    test_retry_cap_counts_before_paying()
    test_lost_ping_keeps_state()
    test_http_errors()
    test_etag_kept_only_after_a_good_parse()
    test_untrusted_links_stay_public()
    print("ok")
