# Wikipedia Search API in Python: list=search, opensearch and generator=search
# Full write-up: https://dev.to/justaduck_246c07523b5cd0d/wikipedia-search-api-in-python-listsearch-opensearch-and-generatorsearch-3l8l

from wiki_search import api, search, search_with_details


def search_all(query, max_results=1000):
    """Page through list=search with sroffset. Wikipedia stops at 10,000."""
    seen, rows, offset = set(), [], 0
    while offset < min(max_results, 10000):
        data = api({"action": "query", "list": "search", "srsearch": query,
                    "srlimit": 500, "sroffset": offset, "srprop": ""})
        for hit in data["query"]["search"]:
            if hit["pageid"] not in seen:  # ranking can shift between pages
                seen.add(hit["pageid"])
                rows.append(hit["title"])
        if "continue" not in data:
            break
        offset = data["continue"]["sroffset"]
    return rows


titles = search_all("electric vehicle battery", max_results=1000)
print(len(titles), "unique titles from 2 pages of 500")

rows = search_with_details("electric vehicle battery", limit=50)
print(len(rows), "pages,", sum(1 for r in rows if r["intro"]), "with an intro")

try:
    search("electric vehicle battery", limit=10, offset=10000)
except RuntimeError as e:
    print(e)
