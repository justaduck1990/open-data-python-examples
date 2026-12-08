# Get Coordinates from Wikipedia Articles in Python (Batch, Nearby, Wikidata Fallback)
# Full write-up: https://dev.to/justaduck_246c07523b5cd0d/get-coordinates-from-wikipedia-articles-in-python-batch-nearby-wikidata-fallback-10ei

import csv
import json
import sys
import time
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

UA = "devto-example-script/1.0 (contact: you@example.com)"


def get_json(url, params, tries=4):
    full = url + "?" + urlencode(params)
    for attempt in range(tries):
        try:
            with urlopen(Request(full, headers={"User-Agent": UA}), timeout=30) as r:
                data = json.load(r)
            time.sleep(1)  # one request at a time, about one per second
            return data
        except HTTPError as e:
            if e.code in (429, 503) and attempt < tries - 1:
                time.sleep(int(e.headers.get("Retry-After") or 5))
                continue
            raise


def article_coords(titles, lang="en"):
    """Primary coordinates for up to thousands of titles, 50 per request."""
    api = f"https://{lang}.wikipedia.org/w/api.php"
    out = {}
    for i in range(0, len(titles), 50):
        chunk = titles[i:i + 50]
        params = {
            "action": "query", "format": "json", "formatversion": 2,
            "prop": "coordinates|pageprops", "ppprop": "wikibase_item",
            "coprimary": "all", "colimit": "max", "redirects": 1,
            "titles": "|".join(chunk), "maxlag": 5,
        }
        pages, alias = {}, {t: t for t in chunk}
        while True:
            data = get_json(api, params)
            q = data.get("query", {})
            for step in q.get("normalized", []) + q.get("redirects", []):
                for src, dst in alias.items():
                    if dst == step["from"]:
                        alias[src] = step["to"]
            for p in q.get("pages", []):
                page = pages.setdefault(p["title"], {"missing": "missing" in p,
                                                     "coords": [], "qid": None})
                page["coords"] += p.get("coordinates", [])
                page["qid"] = page["qid"] or p.get("pageprops", {}).get("wikibase_item")
            if "continue" not in data:
                break
            params.update(data["continue"])
        for src, title in alias.items():
            page = pages.get(title, {"missing": True, "coords": [], "qid": None})
            primary = [c for c in page["coords"] if c.get("primary")]
            out[src] = {
                "title": title,
                "missing": page["missing"],
                "qid": page["qid"],
                "lat": primary[0]["lat"] if primary else None,
                "lon": primary[0]["lon"] if primary else None,
                "globe": primary[0]["globe"] if primary else None,
                "secondary": len(page["coords"]) - len(primary),
            }
    return out


def wikidata_p625(qids):
    """Fallback: coordinate location (P625) from Wikidata, 50 items per request."""
    found = {}
    for i in range(0, len(qids), 50):
        data = get_json("https://www.wikidata.org/w/api.php", {
            "action": "wbgetentities", "format": "json", "props": "claims",
            "ids": "|".join(qids[i:i + 50]), "maxlag": 5,
        })
        for qid, entity in data.get("entities", {}).items():
            claims = [c for c in entity.get("claims", {}).get("P625", [])
                      if c["rank"] != "deprecated"
                      and c["mainsnak"].get("snaktype") == "value"]
            claims.sort(key=lambda c: c["rank"] != "preferred")
            if claims:
                v = claims[0]["mainsnak"]["datavalue"]["value"]
                globe = "earth" if v["globe"].endswith("/Q2") else v["globe"]
                found[qid] = (v["latitude"], v["longitude"], globe)
    return found


if __name__ == "__main__":
    titles = ["Eiffel Tower", "UK", "Danube", "Battle of Hastings",
              "Route 66", "Ada Lovelace", "Tranquility Base", "Atlantis (fake page)"]
    rows = article_coords(titles)
    need = [r["qid"] for r in rows.values() if r["lat"] is None and r["qid"]]
    p625 = wikidata_p625(need) if need else {}
    w = csv.writer(sys.stdout)
    w.writerow(["input", "title", "lat", "lon", "globe", "secondary", "source"])
    for src, r in rows.items():
        lat, lon, globe, source = r["lat"], r["lon"], r["globe"], "wikipedia"
        if lat is None and r["qid"] in p625:
            (lat, lon, globe), source = p625[r["qid"]], "wikidata P625"
        elif lat is None:
            source = "missing page" if r["missing"] else "none"
        w.writerow([src, r["title"], lat, lon, globe, r["secondary"], source])
