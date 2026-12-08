# Wikipedia API: Get a Whole Article as Plain Text in Python (for RAG)
# Full write-up: https://dev.to/justaduck_246c07523b5cd0d/wikipedia-api-get-a-whole-article-as-plain-text-in-python-for-rag-4j6d

import json
import re
import time
import urllib.parse
import urllib.request
import urllib.error

LANG = "en"
API = f"https://{LANG}.wikipedia.org/w/api.php"
# Wikimedia asks every client to send a descriptive User-Agent with a contact.
UA = "devto-example-script/1.0 (contact: you@example.com)"
PAUSE = 1.0  # seconds between requests
DROP = {"See also", "Notes", "Explanatory notes", "References", "Citations",
        "Bibliography", "Further reading", "External links", "Sources"}


def api(**params):
    params.update(format="json", formatversion="2", maxlag="5")
    url = API + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = json.load(resp)
            time.sleep(PAUSE)
            if data.get("error", {}).get("code") == "maxlag":
                time.sleep(5)
                continue
            return data
        except urllib.error.HTTPError as e:
            if e.code in (429, 503) and attempt < 3:
                time.sleep(int(e.headers.get("Retry-After", 5)))
                continue
            raise
    raise RuntimeError("gave up after retries")


def licence():
    info = api(action="query", meta="siteinfo", siprop="rightsinfo")
    return info["query"]["rightsinfo"]  # {"url": ..., "text": ...}


def fetch_article(title):
    # One title per request: whole-article extracts are limited to 1 page.
    data = api(action="query", titles=title, redirects="1",
               prop="extracts|info", explaintext="1", inprop="url")
    page = data["query"]["pages"][0]
    if page.get("missing") or page.get("invalid"):
        return None
    redirects = data["query"].get("redirects", [])
    page["redirected_from"] = redirects[0]["from"] if redirects else None
    return page


def split_sections(text):
    """Yield (heading_path, body) using the '== Heading ==' lines."""
    path, body = ["Introduction"], []
    for line in text.split("\n"):
        m = re.fullmatch(r"(=+) (.+?) \1", line.strip())
        if m:
            yield " > ".join(path), "\n".join(body).strip()
            level = len(m.group(1)) - 1  # '==' is level 1
            path = path[:level - 1] + [m.group(2)]
            body = []
        else:
            body.append(line)
    yield " > ".join(path), "\n".join(body).strip()


def chunks_for(title, lic):
    page = fetch_article(title)
    if page is None:
        print(f"skip {title!r}: no such article")
        return []
    rows = []
    for section, body in split_sections(page["extract"]):
        if not body or section.split(" > ")[0] in DROP:
            continue
        rows.append({
            "title": page["title"],
            "section": section,
            "text": body,
            "url": page["fullurl"],
            "revid": page["lastrevid"],
            "license": lic["text"],
            "license_url": lic["url"],
            "attribution": f'"{page["title"]}" from Wikipedia, by Wikipedia '
                           f'contributors, {page["fullurl"]}, {lic["text"]}. '
                           "Converted to plain text and split by section.",
        })
    print(f'{page["title"]} (from {page["redirected_from"]!r}): '
          f'{len(page["extract"])} chars, {len(rows)} chunks kept')
    return rows


if __name__ == "__main__":
    titles = ["Ada Lovelace", "UK", "Pythagorean theorem", "Asdfqwerty zxcv"]
    lic = licence()
    rows = [r for t in titles for r in chunks_for(t, lic)]
    with open("wikipedia_chunks.jsonl", "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(len(rows), "chunks written")
    first = dict(rows[1], text=rows[1]["text"][:80] + "...")
    print(json.dumps(first, indent=2, ensure_ascii=False))
