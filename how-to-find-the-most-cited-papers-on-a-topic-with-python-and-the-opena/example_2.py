# How to Find the Most Cited Papers on a Topic with Python and the OpenAlex API
# Full write-up: https://dev.to/justaduck_246c07523b5cd0d/how-to-find-the-most-cited-papers-on-a-topic-with-python-and-the-openalex-api-mh9

import csv
import json
import re
import urllib.parse
import urllib.request

API = "https://api.openalex.org/works"
HEADERS = {"User-Agent": "paper-search-example/0.1 (you@example.com)"}

def most_cited(topic, years=None, work_type=None, n=20, field="title.search"):
    filters = [f"{field}:{topic}"]
    if years:
        filters.append(f"publication_year:{years}")      # e.g. "2014-2016" or "2023"
    if work_type:
        filters.append(f"type:{work_type}")              # e.g. "review", "article"
    params = {
        "filter": ",".join(filters),
        "sort": "cited_by_count:desc",
        "per_page": 100,                                 # documented maximum per page
        "select": "id,doi,display_name,publication_year,type,cited_by_count",
    }
    req = urllib.request.Request(f"{API}?{urllib.parse.urlencode(params)}", headers=HEADERS)
    with urllib.request.urlopen(req, timeout=60) as r:
        data = json.load(r)

    # The same paper can appear twice (preprint + published version).
    # Keep the higher-cited record per normalized title and note the other one.
    best = {}
    for w in data["results"]:
        key = re.sub(r"[^a-z0-9]", "", (w["display_name"] or "").lower())
        if key in best:
            best[key]["also"].append(f"{w['type']} {w['doi']} ({w['cited_by_count']})")
            continue
        best[key] = {**w, "also": []}
    rows = list(best.values())[:n]
    return data["meta"]["count"], rows

total, rows = most_cited("image recognition", years="2014-2016", n=8)
print(f"{total:,} matching works; top {len(rows)} after merging duplicates")
for w in rows:
    print(f"{w['cited_by_count']:>7}  {w['publication_year']}  {w['type']:<16} {w['display_name'][:60]}")
    for other in w["also"]:
        print(f"{'':>15}also: {other}")

with open("most_cited.csv", "w", newline="") as f:
    out = csv.writer(f)
    out.writerow(["cited_by_count", "year", "type", "title", "doi", "duplicates"])
    for w in rows:
        out.writerow([w["cited_by_count"], w["publication_year"], w["type"],
                      w["display_name"], w["doi"], "; ".join(w["also"])])
