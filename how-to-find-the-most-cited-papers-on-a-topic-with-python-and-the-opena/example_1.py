# How to Find the Most Cited Papers on a Topic with Python and the OpenAlex API
# Full write-up: https://dev.to/justaduck_246c07523b5cd0d/how-to-find-the-most-cited-papers-on-a-topic-with-python-and-the-openalex-api-mh9

import json
import urllib.parse
import urllib.request

HEADERS = {"User-Agent": "paper-search-example/0.1 (you@example.com)"}

def top_works(params, n=3):
    params = {**params, "sort": "cited_by_count:desc", "per_page": n,
              "select": "display_name,publication_year,cited_by_count"}
    url = "https://api.openalex.org/works?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    print(f"{data['meta']['count']:,} matches")
    for w in data["results"]:
        print(f"  {w['cited_by_count']:>6}  {w['publication_year']}  {w['display_name'][:70]}")

print("search=")
top_works({"search": "intermittent fasting", "filter": "type:review"})
print("title.search")
top_works({"filter": "title.search:intermittent fasting,type:review"})
