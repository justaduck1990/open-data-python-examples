# Free Remote Jobs API in Python: Jobicy's New /api/jobs Endpoint and Remote OK
# Full write-up: https://dev.to/justaduck_246c07523b5cd0d/free-remote-jobs-api-in-python-jobicys-new-apijobs-endpoint-and-remote-ok-2fhm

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
