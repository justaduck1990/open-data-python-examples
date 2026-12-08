# Wikipedia Search API in Python: list=search, opensearch and generator=search
# Full write-up: https://dev.to/justaduck_246c07523b5cd0d/wikipedia-search-api-in-python-listsearch-opensearch-and-generatorsearch-3l8l

import html
import json
import re
import time
import urllib.parse
import urllib.request

API = "https://en.wikipedia.org/w/api.php"
# Wikimedia blocks requests without a descriptive User-Agent. Put your own contact in it.
UA = "devto-example-script/1.0 (contact: you@example.com)"


def api(params):
    params = {**params, "format": "json", "formatversion": "2"}
    url = API + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.load(resp)
    time.sleep(1)  # one request at a time, about one per second
    if "error" in data:
        raise RuntimeError(data["error"]["code"] + ": " + data["error"]["info"])
    return data


def clean(snippet):
    """Search snippets are HTML: <span class="searchmatch"> plus entities."""
    return html.unescape(re.sub(r"<[^>]+>", "", snippet))


def article_url(title):
    return "https://en.wikipedia.org/wiki/" + urllib.parse.quote(title.replace(" ", "_"))


def search(query, limit=10, offset=0):
    """Full-text search: list=search. Returns (total_hits, rows)."""
    data = api({
        "action": "query", "list": "search", "srsearch": query,
        "srlimit": limit, "sroffset": offset,
        "srprop": "snippet|wordcount|timestamp",
    })
    rows = []
    for i, hit in enumerate(data["query"]["search"], start=offset + 1):
        rows.append({
            "rank": i,
            "title": hit["title"],
            "url": article_url(hit["title"]),
            "words": hit["wordcount"],
            "snippet": clean(hit["snippet"]),
        })
    return data["query"]["searchinfo"]["totalhits"], rows


def search_with_details(query, limit=10):
    """generator=search: search + URL + description + intro + thumbnail in one call."""
    data = api({
        "action": "query", "generator": "search", "gsrsearch": query,
        "gsrlimit": limit,  # extracts are capped at 20 pages per request
        "prop": "info|description|extracts|pageimages",
        "inprop": "url",
        "exintro": 1, "explaintext": 1, "exsentences": 1, "exlimit": "max",
        "piprop": "thumbnail", "pithumbsize": 200, "pilimit": "max",
    })
    pages = sorted(data["query"]["pages"], key=lambda p: p["index"])  # pages come unordered
    return [{
        "rank": p["index"],
        "title": p["title"],
        "url": p["fullurl"],
        "description": p.get("description"),
        "intro": p.get("extract"),
        "thumbnail": p.get("thumbnail", {}).get("source"),
    } for p in pages]


def suggest(prefix, limit=5):
    """Title autocomplete: action=opensearch (prefix match on titles, not full text)."""
    data = api({"action": "opensearch", "search": prefix, "limit": limit})
    return list(zip(data[1], data[3]))  # [query, titles, descriptions, urls]


if __name__ == "__main__":
    q = "electric vehicle battery"

    total, rows = search(q, limit=5)
    print(f"list=search: {total} hits for {q!r}")
    for r in rows:
        print(r["rank"], r["title"], "|", r["words"], "words")
        print("  ", r["url"])
        print("  ", r["snippet"][:90])

    print("\ngenerator=search:")
    for r in search_with_details(q, limit=3):
        print(r["rank"], r["title"], "|", r["description"])
        print("  ", r["intro"][:90])
        print("  ", (r["thumbnail"] or "no image")[:90])

    print("\nopensearch:")
    for title, url in suggest("electric vehicle bat"):
        print(title, "|", url)

    print("\nincategory:")
    total, rows = search('battery incategory:"Electric vehicles"', limit=5)
    print(total, "hits")
    for r in rows:
        print(r["rank"], r["title"])
