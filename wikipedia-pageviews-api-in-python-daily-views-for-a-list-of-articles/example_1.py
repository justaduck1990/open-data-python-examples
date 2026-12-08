# Wikipedia Pageviews API in Python: Daily Views for a List of Articles
# Full write-up: https://dev.to/justaduck_246c07523b5cd0d/wikipedia-pageviews-api-in-python-daily-views-for-a-list-of-articles-3h50

import json
import time
from datetime import datetime, timedelta, timezone
from urllib.error import HTTPError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

UA = "ExampleResearch/0.1 (admin@example.com) python-urllib"  # put your own contact here
PV = "https://wikimedia.org/api/rest_v1/metrics/pageviews"


def get_json(url):
    for attempt in range(5):
        try:
            with urlopen(Request(url, headers={"User-Agent": UA}), timeout=30) as r:
                return json.load(r)
        except HTTPError as e:
            if e.code == 404:                      # no data for this title / range
                return None
            if e.code in (429, 503):               # back off, honour Retry-After
                time.sleep(int(e.headers.get("Retry-After") or 5) * (attempt + 1))
                continue
            raise
    raise RuntimeError("still rate-limited: " + url)


def daily_views(title, start, end, lang="en", agent="user"):
    """[(YYYYMMDD, views), ...] for one article; start/end are YYYYMMDD, inclusive."""
    article = quote(title.replace(" ", "_"), safe="")   # "/" in "AC/DC" must become %2F
    url = f"{PV}/per-article/{lang}.wikipedia.org/all-access/{agent}/{article}/daily/{start}/{end}"
    data = get_json(url)
    return [] if data is None else [(i["timestamp"][:8], i["views"]) for i in data["items"]]


print(daily_views("Ada Lovelace", "20261127", "20261129"))
