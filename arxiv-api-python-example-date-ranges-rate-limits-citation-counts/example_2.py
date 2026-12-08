# arXiv API Python Example: Date Ranges, Rate Limits, Citation Counts
# Full write-up: https://dev.to/justaduck_246c07523b5cd0d/arxiv-api-python-example-date-ranges-rate-limits-citation-counts-4a8d

import json
import time
import urllib.error
import urllib.parse
import urllib.request

HEADERS = {"User-Agent": "paper-search-example/0.1 (you@example.com)"}

def get_json(url):
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            if e.code == 429 and attempt < 3:
                time.sleep(int(e.headers.get("Retry-After", "5")))
                continue
            raise

def citation_count(doi):
    work = get_json("https://api.openalex.org/works/doi:" + urllib.parse.quote(doi, safe="/"))
    if work is None:
        return None
    return {"doi": doi, "title": work["title"], "year": work["publication_year"],
            "cited_by_count": work["cited_by_count"],
            "is_oa": work["open_access"]["is_oa"]}

for doi in ["10.4274/dir.2023.232417", "10.48550/arXiv.1706.03762", "10.1234/does-not-exist"]:
    print(citation_count(doi) or f"{doi}: not in OpenAlex")
    time.sleep(1)
