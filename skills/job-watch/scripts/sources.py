"""Job sources. Each turns one config entry into a list of job dicts; see CONTRIBUTING.md."""

import html
import ipaddress
import json
import re
import socket
import sys
from datetime import datetime, timezone
from urllib.parse import quote, urlsplit

# Never fetch pages from these hosts: their terms ban automated access.
NO_FETCH = ("linkedin.com", "indeed.com", "glassdoor.com")
WORKDAY_FRESH = ("Posted Today", "Posted Yesterday")
HN_API = "https://hn.algolia.com/api/v1/search_by_date"
HN_STORIES = HN_API + "?tags=story,author_whoishiring&hitsPerPage=5"
REMOTEOK = "https://remoteok.com/api"
JOBICY = "https://jobicy.com/api/jobs?count=50"


def strip_tags(markup):
    markup = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", markup)
    text = html.unescape(re.sub(r"<[^>]+>", " ", markup))
    return re.sub(r"\s+", " ", text).strip()


def iso(value):
    return datetime.fromisoformat(value).astimezone(timezone.utc) if value else None


def epoch(value, ms=False):
    if value is None or value == "":
        return None
    return datetime.fromtimestamp(float(value) / (1000 if ms else 1), timezone.utc)


def fetchable(url):
    """True if url is a public web page we may fetch. Job links are untrusted, so this
    refuses banned hosts and anything that resolves to a private or local address."""
    parts = urlsplit(url)
    host = (parts.hostname or "").lower()
    if parts.scheme not in ("http", "https") or not host:
        return False
    if any(host == d or host.endswith("." + d) for d in NO_FETCH):
        return False
    try:
        addresses = {a[4][0] for a in socket.getaddrinfo(host, parts.port or 443)}
    except (OSError, UnicodeError):
        return False
    # ponytail: checked before the request, so DNS rebinding could still slip through;
    # pin the resolved address in the request if job links ever become hostile.
    return all(ipaddress.ip_address(a.split("%")[0]).is_global for a in addresses)


def records(items, build, where):
    """Build a job from each item, skipping and logging any malformed one."""
    if not isinstance(items, list):
        raise TypeError(
            f"{where}: expected a list of posts, got {type(items).__name__}"
        )
    for item in items:
        try:
            job = build(item)
            ok = job["id"] and job["title"] and job["url"].startswith("http")
        except (KeyError, TypeError, ValueError, AttributeError) as e:
            print(f"{where}: skipped a malformed post ({e!r})", file=sys.stderr)
            continue
        if ok:
            yield job
        else:
            print(f"{where}: skipped a post missing id, title or url", file=sys.stderr)


def load(get, url, **kwargs):
    body = get(url, **kwargs)
    if body is None:
        raise ValueError(f"no body from {url}")
    return json.loads(body)


def cached(get, url):
    """JSON from url, or None when the server says it has not changed."""
    body = get(url, cache=True)
    return None if body is None else json.loads(body)


def greenhouse(slug, get):
    base = f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs"
    data = load(get, base)  # the list without ?content=true is 12x smaller

    def build(j):
        return {
            "id": f"gh:{j['id']}",
            "company": j.get("company_name") or slug,
            "title": j["title"].strip(),
            "locations": [(j.get("location") or {}).get("name") or ""],
            "url": j["absolute_url"],
            "posted": iso(j.get("first_published")),
            "text": "",
            "detail": f"{base}/{j['id']}",
        }

    return list(records(data["jobs"], build, f"greenhouse:{slug}"))


def lever(slug, get, host="api.lever.co"):
    data = load(get, f"https://{host}/v0/postings/{slug}?mode=json")

    def build(j):
        cats = j.get("categories") or {}
        places = cats.get("allLocations") or [cats.get("location") or ""]
        if j.get("workplaceType") == "remote":
            places = [*places, "Remote"]
        sections = [
            f"{s.get('text', '')} {strip_tags(s.get('content', ''))}"
            for s in j.get("lists") or []
        ]
        return {
            "id": f"lever:{j['id']}",
            "company": slug,
            "title": j["text"].strip(),
            "locations": places,
            "url": j["hostedUrl"],
            "posted": epoch(j["createdAt"], ms=True),
            "text": " ".join([j.get("descriptionPlain") or "", *sections]),
        }

    return list(records(data, build, f"lever:{slug}"))


def lever_eu(slug, get):
    return lever(slug, get, "api.eu.lever.co")


def ashby(slug, get):
    data = load(get, f"https://api.ashbyhq.com/posting-api/job-board/{slug}")

    def build(j):
        places = [j.get("location") or ""] + [
            s.get("location") or "" for s in j.get("secondaryLocations") or []
        ]
        # isRemote is also true for hybrid jobs, so only workplaceType counts
        if j.get("workplaceType") == "Remote":
            places.append("Remote")
        return {
            "id": f"ashby:{j['id']}",
            "company": slug,
            "title": j["title"].strip(),
            "locations": places,
            "url": j["jobUrl"],
            "posted": iso(j.get("publishedAt")),
            "text": j.get("descriptionPlain") or "",
        }

    listed = [j for j in data["jobs"] if j.get("isListed", True)]
    return list(records(listed, build, f"ashby:{slug}"))


def simplify(repo, get):
    """A SimplifyJobs-format listings.json, e.g. SimplifyJobs/New-Grad-Positions."""
    url = f"https://raw.githubusercontent.com/{repo}/dev/.github/scripts/listings.json"
    rows = cached(get, url)
    if rows is None:
        return None

    def build(r):
        facts = [f"Category: {r.get('category') or ''}"] + [
            f"{label}: {', '.join(r[key])}"
            for label, key in (
                ("Sponsorship", "sponsorship"),
                ("Degrees", "degrees"),
                ("Terms", "terms"),
            )
            if isinstance(r.get(key), list) and r[key]
        ]
        if isinstance(r.get("sponsorship"), str):
            facts.append(f"Sponsorship: {r['sponsorship']}")
        return {
            "id": f"simplify:{r['id']}",
            "company": r["company_name"],
            "title": r["title"].strip(),
            "locations": list(r.get("locations") or []),
            "url": r["url"],
            "posted": epoch(r.get("date_posted")),
            "text": ". ".join(facts),
            # every row is recorded, so a reactivated one is not mistaken for new
            "closed": not (r.get("active") and r.get("is_visible", True)),
        }

    return list(records(rows, build, f"simplify:{repo}"))


def workday(careers_url, get):
    """A Workday career site, given its public address, e.g. https://x.wd5.myworkdayjobs.com/Site."""
    parts = urlsplit(careers_url)
    host, site = parts.hostname or "", parts.path.strip("/").split("/")[-1]
    if not host.endswith(".myworkdayjobs.com") or not site:
        raise ValueError(f"not a Workday careers address: {careers_url}")
    tenant = host.split(".")[0]
    api = f"https://{host}/wday/cxs/{tenant}/{site}"

    def build(p):
        path = p["externalPath"]
        where = p.get("locationsText") or ""
        return {
            "id": f"wd:{tenant}:{path.rsplit('_', 1)[-1]}",
            "company": tenant,
            "title": p["title"].strip(),
            # "6 Locations" says nothing, so let the filter pass it and Claude judge
            "locations": None if re.fullmatch(r"\d+ Locations", where) else [where],
            "url": f"https://{host}/{site}{path}",
            "posted": None,  # the list only says "Posted Today"
            "text": "",
            "detail": f"{api}{path}",
        }

    jobs = []
    for offset in (0, 20, 40):  # newest first; older pages hold nothing new
        body = {"appliedFacets": {}, "limit": 20, "offset": offset, "searchText": ""}
        page = load(get, f"{api}/jobs", data=json.dumps(body).encode())["jobPostings"]
        fresh = [p for p in page if p.get("postedOn") in WORKDAY_FRESH]
        jobs += records(fresh, build, f"workday:{tenant}")
        if len(fresh) < len(page) or len(page) < 20:
            break
    return jobs


def _demojibake(text):
    # RemoteOK serves some UTF-8 text double-encoded as Latin-1 ("â\x80\x93" for "–").
    try:
        return text.encode("latin-1").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return text


def _hn_job(hit):
    markup = hit["comment_text"]
    first = re.sub(r"\s+", " ", strip_tags(markup.split("<p>")[0]))[:200]
    oid = hit["objectID"]
    return {
        "id": f"hn:{oid}",
        "company": first.split("|")[0].strip(),
        "title": first,
        "locations": [first],
        "url": f"https://news.ycombinator.com/item?id={oid}",
        "posted": iso(hit["created_at"]),
        "text": strip_tags(markup.replace("<p>", "\n")),
    }


def hn(_entry, get):
    stories = load(get, HN_STORIES)
    threads = [
        h for h in stories["hits"] if h["title"].startswith("Ask HN: Who is hiring")
    ]
    if not threads:
        raise ValueError("no Who is hiring thread among the latest whoishiring posts")
    story = threads[0]
    sid = int(story["objectID"])
    url = f"{HN_API}?tags=comment,story_{sid}&hitsPerPage=100"
    data = cached(get, url)
    if data is None:
        return None
    top = [h for h in data["hits"] if h.get("parent_id") == sid]
    return list(records(top, _hn_job, "hn"))


def _remoteok_job(item):
    where = _demojibake(item["location"] or "")
    return {
        "id": f"remoteok:{item['id']}",
        "company": _demojibake(item["company"]),
        "title": _demojibake(item["position"]).strip(),
        "locations": [where, "Remote"] if where else ["Remote"],
        "url": item["url"],
        "posted": epoch(item["epoch"]),
        "text": strip_tags(_demojibake(item["description"])),
    }


def remoteok(_entry, get):
    data = cached(get, REMOTEOK)
    if data is None:
        return None
    return list(records(data[1:], _remoteok_job, "remoteok"))


def _jobicy_job(item):
    geo = [g.strip() for g in item["jobGeo"].split(",") if g.strip()]
    return {
        "id": f"jobicy:{item['id']}",
        "company": item["companyName"],
        "title": strip_tags(item["jobTitle"]),
        "locations": geo + ["Remote"],
        "url": item["url"],
        "posted": iso(item["pubDate"]),
        "text": strip_tags(item["jobDescription"]),
    }


def jobicy(_entry, get):
    data = cached(get, JOBICY)
    if data is None:
        return None
    return list(records(data["jobs"], _jobicy_job, "jobicy"))


def _place(*parts):
    return ", ".join(p.strip() for p in parts if p and p.strip())


def _with_remote(places, remote):
    places = [p for p in places if p]
    return places + ["Remote"] if remote else places or None


def _newest(jobs, limit=100):
    oldest = datetime.min.replace(tzinfo=timezone.utc)
    return sorted(jobs, key=lambda j: j["posted"] or oldest, reverse=True)[:limit]


def recruitee(entry, get):
    slug = quote(entry, safe="")
    data = cached(get, f"https://{slug}.recruitee.com/api/offers/")
    if data is None:
        return None

    def build(o):
        return {
            "id": f"recruitee:{o['id']}",
            "company": o.get("company_name") or entry,
            "title": o["title"].strip(),
            "locations": _with_remote(
                [_place(loc.get("name"), loc.get("country")) for loc in o["locations"]],
                o.get("remote"),
            ),
            "url": o["careers_url"],
            "posted": iso(
                (o.get("published_at") or "").replace(" UTC", "Z").replace(" ", "T")
            ),
            "text": strip_tags(
                (o.get("description") or "") + (o.get("requirements") or "")
            ),
        }

    return _newest(records(data["offers"], build, f"recruitee:{entry}"))


def breezy(entry, get):
    slug = quote(entry, safe="")
    data = cached(get, f"https://{slug}.breezy.hr/json")
    if data is None:
        return None

    def build(p):
        locs = p.get("locations") or [p["location"]]
        return {
            "id": f"breezy:{p['id']}",
            "company": p["company"]["name"],
            "title": p["name"].strip(),
            "locations": _with_remote(
                [loc.get("name") for loc in locs],
                any(loc.get("is_remote") for loc in locs),
            ),
            "url": p["url"],
            "posted": iso(p.get("published_date")),
            "text": "",
        }

    return _newest(records(data, build, f"breezy:{entry}"))


def detail(job, get):
    """Fetch a full description for a job that passed the filters, or return ''."""
    url = job.get("detail") or job["url"]
    if not fetchable(url):
        return ""
    host = urlsplit(url).hostname
    body = get(url)
    if body is None:
        return ""
    if host == "boards-api.greenhouse.io":
        return strip_tags(json.loads(body).get("content") or "")
    if "/wday/cxs/" in url:
        info = json.loads(body)["jobPostingInfo"]
        places = [info.get("location") or "", *(info.get("additionalLocations") or [])]
        return f"Locations: {', '.join(places)}. " + strip_tags(
            info.get("jobDescription") or ""
        )
    return strip_tags(body.decode("utf-8", "replace"))


FETCH = {
    "greenhouse": greenhouse,
    "lever": lever,
    "lever_eu": lever_eu,
    "ashby": ashby,
    "simplify": simplify,
    "workday": workday,
    "hn": hn,
    "remoteok": remoteok,
    "jobicy": jobicy,
    "recruitee": recruitee,
    "breezy": breezy,
}
# Minutes between polls, where a source updates slowly or its terms ask for less.
# Jobicy's terms ask for at most one pass an hour; HN and Remote OK update slowly.
MIN_EVERY = {"simplify": 5, "hn": 15, "remoteok": 15, "jobicy": 60}
