# Find a Tender API Key: Do You Need One? (Python Example)
# Full write-up: https://dev.to/justaduck_246c07523b5cd0d/find-a-tender-api-key-do-you-need-one-python-example-dmo

import time
from collections import Counter

import requests

BASE = "https://www.find-tender.service.gov.uk/api/1.0/ocdsReleasePackages"


def fetch_releases(updated_from, updated_to, max_pages=50):
    """Yield every OCDS release in the window, following links.next."""
    url = BASE
    params = {"updatedFrom": updated_from, "updatedTo": updated_to, "limit": 100}
    pages = 0
    while url and pages < max_pages:
        r = requests.get(url, params=params, timeout=30)
        if r.status_code in (429, 503):
            time.sleep(int(r.headers.get("Retry-After", "60")))
            continue
        r.raise_for_status()
        package = r.json()
        yield from package["releases"]
        url = package.get("links", {}).get("next")  # already carries the cursor
        params = None
        pages += 1
        time.sleep(2)  # no published rate limit; be gentle


releases = list(fetch_releases("2026-11-30T09:00:00", "2026-11-30T12:00:00"))
print(len(releases), "releases")
print(Counter(tag for rel in releases for tag in rel["tag"]).most_common(5))

# Open opportunities: any tag that starts with "tender" (tender, tenderUpdate, ...)
for rel in releases:
    if not any(tag.startswith("tender") for tag in rel["tag"]):
        continue
    tender = rel["tender"]
    print(rel["id"], "|", rel["buyer"]["name"], "|", tender["title"],
          "| closes", tender.get("tenderPeriod", {}).get("endDate"))
