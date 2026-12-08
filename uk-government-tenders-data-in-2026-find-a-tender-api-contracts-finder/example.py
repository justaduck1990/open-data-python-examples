# UK Government Tenders Data in 2026: Find a Tender API, Contracts Finder API, or a Ready-Made Tool?
# Full write-up: https://dev.to/justaduck_246c07523b5cd0d/uk-government-tenders-data-in-2026-find-a-tender-api-contracts-finder-api-or-a-ready-made-tool-5967

import json
import urllib.parse
import urllib.request

URL = "https://www.find-tender.service.gov.uk/api/1.0/ocdsReleasePackages"
params = {
    "updatedFrom": "2026-11-20T10:00:00",
    "updatedTo": "2026-11-20T11:00:00",
    "limit": 100,
}

releases = []
url = URL + "?" + urllib.parse.urlencode(params)
while url:
    with urllib.request.urlopen(url, timeout=60) as resp:
        package = json.load(resp)
    releases += package["releases"]
    url = package.get("links", {}).get("next")

tenders = [r for r in releases if "tender" in r["tag"]]
print(f"{len(releases)} releases, {len(tenders)} tagged tender")
for r in tenders:
    t = r["tender"]
    print(r["ocid"], "|", r["buyer"]["name"], "|", t["title"][:60])
