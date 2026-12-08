# Free Remote Jobs API in Python: Jobicy's New /api/jobs Endpoint and Remote OK

Originally published on DEV: https://dev.to/justaduck_246c07523b5cd0d/free-remote-jobs-api-in-python-jobicys-new-apijobs-endpoint-and-remote-ok-2fhm

> Disclosure: I built the Apify Actor mentioned near the end of this post.

**Jobicy and Remote OK both publish free, keyless JSON feeds of remote jobs: `https://jobicy.com/api/jobs` and `https://remoteok.com/api`.** Jobicy moved to that unified `/api/jobs` endpoint recently; the older `/api/v2/remote-jobs` still answers, but now with a `migrationNotice` telling you to switch. Both boards let you reuse the jobs as long as you credit them and link back in the way they ask, and those rules are easy to miss.

This post shows a small standard-library script that reads both feeds into one CSV, the Jobicy cursor rules that return HTTP 400 when you get them wrong, two Remote OK quirks, and the exact attribution wording from each board.

## Which endpoints, and what do they return?

| | Remote OK | Jobicy |
|---|---|---|
| Endpoint | `GET https://remoteok.com/api` | `GET https://jobicy.com/api/jobs` |
| Key | none | none for the public API |
| What you get | the latest ~100 jobs in one array | jobs published in the last 7 days, up to 100 per page |
| Paging | none | `nextCursor` → `cursor` |
| Filters | none | `count`, `geo`, `industry`, `tag` and more |
| Salary | `salary_min` / `salary_max`, no currency or period | `salaryMin`, `salaryMax`, `salaryCurrency`, `salaryPeriod` |

Jobicy's [API documentation](https://jobicy.com/jobs-rss-feed) (updated 26 November 2026) says no account or authentication header is required, `count` accepts 1–100, and the shared limit is "30 requests per second per IP address". Remote OK does not publish a rate limit that I could find, and its feed is a single request anyway. I stayed at one request per second per host.

When I called the old Jobicy endpoint on 1 December 2026, the response carried this field:

```json
"migrationNotice": "You are using a legacy API endpoint. We recommend migrating to our new unified Jobs API endpoint at https://jobicy.com/api/jobs. Please update your integration accordingly."
```

Most tutorials still use `/api/v2/remote-jobs`, so if you copied one, now is a good time to switch.

## What attribution do Remote OK and Jobicy require?

This is the part people skip. Both rules come from the boards themselves, checked on 1 December 2026.

**Remote OK** puts its terms in the first element of the API response:

> "Please link back (with follow, and without nofollow!) to the URL on Remote OK and mention Remote OK as a source, so we get traffic back from your site. If you do not we'll have to suspend API access."

The same notice says not to use the Remote OK logo "without written permission as it's a registered trademark", while using the name Remote OK is fine. The [legal page](https://remoteok.com/legal) adds that you link back "on the page or app screen where you use the data". In practice: a normal `<a href="{url}">` to the job's Remote OK page, no `rel="nofollow"`, the words "Remote OK" next to it, and no logo. Their `robots.txt` also sets `ai-train=no`.

**Jobicy** says the same thing in its response (`friendlyNotice`) and in its FAQ, which lists "two simple ones": credit Jobicy as the original source, and "keep apply links from the free API pointing to the original job pages on Jobicy". The fair use section adds: "Do not present Jobicy listings as your own original job postings or remove source attribution." The FAQ also says plainly that you may store, redistribute and build commercial products on the data, including your own job board or aggregator.

So the safe pattern is to carry three things on every row: the source name, the source job URL, and an apply URL that points at that same Jobicy page.

What about other boards? Himalayas' [terms](https://himalayas.app/terms) say "Do not pass them on to third parties, such as other job boards, aggregators", and Remotive's API notice asks: "Please do not submit Remotive jobs to third Party websites". That is why I left both out of this script.

## How do I read both feeds into one CSV in Python?

Standard library only, tested with Python 3.9. Put your own app name and contact in `UA`.

```python
import csv
import html
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

UA = "ExampleResearch admin@example.com"  # use your own app name and contact
REMOTEOK = "https://remoteok.com/api"
JOBICY = "https://jobicy.com/api/jobs"
_last = {}


def get_json(url, tries=4):
    """GET with at most one request per second per host, and backoff on 429."""
    host = urllib.parse.urlsplit(url).netloc
    for attempt in range(tries):
        wait = 1.0 - (time.time() - _last.get(host, 0))
        if wait > 0:
            time.sleep(wait)
        _last[host] = time.time()
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                return json.load(resp)
        except urllib.error.HTTPError as e:
            if e.code != 429 or attempt == tries - 1:
                raise
            retry = e.headers.get("Retry-After")
            time.sleep(int(retry) if retry and retry.isdigit() else 2 ** (attempt + 2))


def fix_mojibake(text):
    """Undo UTF-8 text that was decoded as Latin-1/cp1252 once too often ("CancÃºn")."""
    if not text or not any(m in text for m in ("Ã", "Â", "â€")):
        return text
    for enc in ("latin-1", "cp1252"):
        try:
            return text.encode(enc).decode("utf-8")
        except UnicodeError:
            pass
    return text  # leave it alone if it does not round-trip


def clean(text):
    """Fix double-encoded UTF-8, then turn HTML entities like "&#038;" back into "&"."""
    return html.unescape(fix_mojibake(text)) if text else text


def remoteok_jobs():
    data = get_json(REMOTEOK)
    legal, jobs = data[0], data[1:]  # first element is the terms notice, not a job
    print("Remote OK notice:", legal["legal"][:72] + "...")
    for j in jobs:
        yield {
            "source": "Remote OK",
            "id": j["id"],
            "title": clean(j.get("position")),
            "company": clean(j.get("company")),
            "location": j.get("location"),
            "published": j.get("date"),
            "salary": f'{j["salary_min"]}-{j["salary_max"]} (no currency given)' if j.get("salary_min") else "",
            "source_url": j["url"],  # link back with a normal (followed) link
            "apply_url": j.get("apply_url") or j["url"],
        }


def jobicy_jobs(**filters):
    params = {"count": 100, **filters}
    cursor, pages = None, 0
    while True:
        query = dict(params, **({"cursor": cursor} if cursor else {}))
        data = get_json(JOBICY + "?" + urllib.parse.urlencode(query))
        pages += 1
        for j in data["jobs"]:
            salary = ""
            if j.get("salaryMin"):
                salary = f'{j["salaryMin"]}-{j.get("salaryMax")} {j.get("salaryCurrency")} {j.get("salaryPeriod")}'
            yield {
                "source": "Jobicy",
                "id": j["id"],
                "title": clean(j.get("jobTitle")),
                "company": clean(j.get("companyName")),
                "location": j.get("jobGeo"),
                "published": j.get("pubDate"),
                "salary": salary,
                "source_url": j["url"],
                "apply_url": j["url"],  # free API: apply must go to the Jobicy page
            }
        cursor = data.get("nextCursor")
        if not cursor:  # same filters on every page; stop at null
            print(f"Jobicy pages read: {pages}")
            return


if __name__ == "__main__":
    rows = list(remoteok_jobs()) + list(jobicy_jobs(industry="engineering"))
    seen, unique = set(), []
    for r in rows:
        key = (r["source"], str(r["id"]))
        if key not in seen:
            seen.add(key)
            unique.append(r)
    with open("remote_jobs.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=unique[0].keys())
        w.writeheader()
        w.writerows(unique)
    by_source = {}
    for r in unique:
        by_source[r["source"]] = by_source.get(r["source"], 0) + 1
    print("rows:", by_source)
    print("with salary:", sum(1 for r in unique if r["salary"]))
    for r in unique[:2] + [r for r in unique if r["source"] == "Jobicy"][:2]:
        print(" |", r["source"], "|", r["title"], "|", r["location"], "|", r["salary"] or "-")
```

Output when I ran it on 4 December 2026 (4 requests):

```plaintext
Remote OK notice: API Terms of Service: Please link back (with follow, and without nofollo...
Jobicy pages read: 3
rows: {'Remote OK': 100, 'Jobicy': 241}
with salary: 162
 | Remote OK | Technical Senior Manager | US Only | 98000-163000 (no currency given)
 | Remote OK | Director, Total Rewards & People | US Only | -
 | Jobicy | Frontend Software Engineer | EMEA,  LATAM | -
 | Jobicy | Engineering Manager | EMEA,  LATAM,  Canada,  USA | -
```

The feeds are live, so your counts and titles will differ. (Between my test runs on 1 and 4 December the Jobicy count moved from 241 to 242 and back to 241, as jobs came in and aged out.)

## What goes wrong with the Jobicy cursor and filters?

I hit each of these on 1 December 2026:

**1. Changing filters mid-traversal.** I took a cursor from an `industry=engineering` request and sent it with `industry=data-science`:

```json
{"success":false,"error":"Cursor does not match the filters. Keep all filters and ordering unchanged."} HTTP 400
```

The docs say the same applies to a modified cursor or one older than 24 hours. Remove `cursor` and start again.

**2. Using a category label as a filter.** The `jobIndustry` field on each job holds display names like "Software Engineering", but the `industry` filter wants slugs. `industry=Software Engineering` returns:

```json
{"success":false,"error":"Invalid 'industry' value. Use a supported slug or a comma-separated list of supported slugs."} HTTP 400
```

Get the current slugs from `https://jobicy.com/api/jobs?get=industries` (and `?get=locations`). Some are not obvious: on 1 December "DevOps & Infrastructure" was `admin` and "Product & Operations" was `management`.

**3. Asking for more than 100.** `count=500` did not fail. It returned HTTP 200 with `"appliedFilters": {"count": 100}`. If you assume one page holds everything, you silently lose jobs. Check `appliedFilters` and follow `nextCursor`.

**4. Polling too often, or at minute 00.** The feed is a 7-day window with a three-hour publication delay. The FAQ says to "Start a new automated pass no more than once per hour" and to schedule away from minute 00. A couple of passes a day is enough.

**5. Treating a missing job as closed.** A job that leaves the 7-day feed can still be open. Jobicy has a separate `/api/jobs/status?ids=...` endpoint (up to 100 IDs) that returns `active`, `closed` or `unknown`.

## What are the Remote OK quirks?

**The first element is not a job.** It is the terms notice (`legal` and `last_updated`). Slice it off with `data[1:]`, or you get a "job" with no title.

**Salaries have no currency or period.** On 4 December, 21 of 100 Remote OK jobs had a non-zero `salary_min`, but the API gives only the two numbers. Do not assume USD per year; label them as unknown, as the script does.

**Descriptions are often double-encoded.** This one has a [Stack Overflow question](https://stackoverflow.com/questions/65929431) about weird "â" characters. On 4 December, 72 of the 100 descriptions had text like `CancÃºn`. The `fix_mojibake()` function above repaired all 72 (all with Latin-1; the cp1252 fallback, for "â€" sequences, was not needed in this run):

```python
from remote_jobs import get_json, fix_mojibake

jobs = get_json("https://remoteok.com/api")[1:]
broken = [j for j in jobs if fix_mojibake(j["description"]) != j["description"]]
print(f"{len(broken)} of {len(jobs)} descriptions needed fixing")
s = next(j["description"] for j in broken if "CancÃºn" in j["description"])
print("before:", s[s.find("CancÃºn"):][:7], "| after:", fix_mojibake(s)[fix_mojibake(s).find("Cancún"):][:6])
```

```plaintext
72 of 100 descriptions needed fixing
before: CancÃºn | after: Cancún
```

It only touches text that contains the telltale characters and round-trips cleanly; anything else is returned unchanged.

## What if I want this on a schedule without maintaining it?

There is a hosted version of this on Apify: [remote-jobs-remoteok-jobicy](https://apify.com/justaduck/remote-jobs-remoteok-jobicy). It runs on a schedule, needs no code, and exports CSV, JSON or Excel. See its Store page for the current price.

## FAQ

### Do I need an API key for Jobicy or Remote OK?

No. Both feeds answer a plain GET with no key. Jobicy has an optional paid "Commercial" key that swaps `url` for the employer's original application link when one exists; its docs price that at US$0.01 once per job per key. Without the key, `url` is always the Jobicy job page, which is also what its apply-link rule asks you to use.

### Is `/api/v2/remote-jobs` shut down?

Not on 1 December 2026: it still returned jobs, plus a `migrationNotice` recommending `https://jobicy.com/api/jobs`. The response format is the same envelope, so switching is mostly a URL change, and the new docs describe the cursor rules for `/api/jobs`.

### How many jobs can I get from Remote OK and Jobicy?

Remote OK's feed returned 100 jobs plus the notice. Jobicy covers jobs published in the last 7 days; with no filters that was about 1,500 on 1 December, at 100 per page. There is no way to get older Jobicy jobs from the feed.

### Can I use these jobs on my own job board?

Jobicy's FAQ says yes, including commercial use, as long as you credit Jobicy and keep apply links on Jobicy. Remote OK publishes the API for reuse with a followed link back and the name Remote OK, and asks you not to use its logo. Read both pages yourself before launching; terms change.

### Why do some Remote OK jobs show odd characters like "Â"?

Many descriptions in the feed are UTF-8 text that was decoded as Latin-1 once too often. Encoding back to Latin-1 (or cp1252) and decoding as UTF-8 repairs it, as shown above.

Are you still on Jobicy's v2 endpoint, or have you already switched to `/api/jobs`?

Disclosure: I built the Apify Actor mentioned in this post.
