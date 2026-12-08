# arXiv API Python Example: Date Ranges, Rate Limits, Citation Counts
# Full write-up: https://dev.to/justaduck_246c07523b5cd0d/arxiv-api-python-example-date-ranges-rate-limits-citation-counts-4a8d

import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

API = "https://export.arxiv.org/api/query"
NS = {"a": "http://www.w3.org/2005/Atom",
      "arxiv": "http://arxiv.org/schemas/atom",
      "os": "http://a9.com/-/spec/opensearch/1.1/"}
HEADERS = {"User-Agent": "paper-search-example/0.1 (you@example.com)"}

def arxiv_search(query, date_from, date_to, page_size=100, max_results=300):
    # submittedDate takes YYYYMMDDHHMM in GMT; TO is a literal keyword
    q = f"{query} AND submittedDate:[{date_from}0000 TO {date_to}2359]"
    start, rows = 0, []
    while start < max_results:
        params = urllib.parse.urlencode({
            "search_query": q, "start": start, "max_results": page_size,
            "sortBy": "submittedDate", "sortOrder": "descending"})
        req = urllib.request.Request(f"{API}?{params}", headers=HEADERS)
        with urllib.request.urlopen(req, timeout=60) as r:
            root = ET.fromstring(r.read())
        total = int(root.find("os:totalResults", NS).text)
        entries = root.findall("a:entry", NS)
        for e in entries:
            doi = e.find("arxiv:doi", NS)
            rows.append({
                "id": e.find("a:id", NS).text.rsplit("/abs/", 1)[1],
                "title": " ".join(e.find("a:title", NS).text.split()),
                "published": e.find("a:published", NS).text[:10],
                "primary": e.find("arxiv:primary_category", NS).get("term"),
                "doi": doi.text if doi is not None else None,
            })
        start += page_size
        if not entries or start >= total:
            break
        time.sleep(3)  # arXiv asks for no more than 1 request every 3 seconds
    return total, rows

total, papers = arxiv_search('cat:cs.CL AND abs:"retrieval augmented generation"',
                             "20251101", "20251107")
print("totalResults:", total, "fetched:", len(papers))
for p in papers[:3]:
    print(p)
