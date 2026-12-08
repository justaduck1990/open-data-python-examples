# Wikipedia Pageviews API in Python: Daily Views for a List of Articles
# Full write-up: https://dev.to/justaduck_246c07523b5cd0d/wikipedia-pageviews-api-in-python-daily-views-for-a-list-of-articles-3h50

def canonical_titles(titles, lang="en"):
    """Map each input to the real article title (case, underscores, redirects). Max 50 per call."""
    q = urlencode({"action": "query", "titles": "|".join(titles), "redirects": 1,
                   "format": "json", "formatversion": 2})
    d = get_json(f"https://{lang}.wikipedia.org/w/api.php?{q}")["query"]
    step = {m["from"]: m["to"] for k in ("normalized", "redirects") for m in d.get(k, [])}
    missing = {p["title"] for p in d["pages"] if p.get("missing") or p.get("invalid")}
    out = {}
    for t in titles:
        x = t
        while x in step:
            x = step[x]
        out[t] = None if x in missing else x
    return out


end = datetime.now(timezone.utc).date() - timedelta(days=1)
start = end - timedelta(days=29)
s, e = start.strftime("%Y%m%d"), end.strftime("%Y%m%d")

inputs = ["UK", "ada lovelace", "Alan_Turing", "AC/DC", "Grace Hopper", "Not A Real Page 123"]
totals = {}
for raw, title in canonical_titles(inputs).items():
    if title is None:
        print(f"skip {raw!r}: no such article")
        continue
    rows = daily_views(title, s, e)
    totals[title] = sum(v for _, v in rows)
    print(f"{raw!r} -> {title!r}: {len(rows)} days, last day {rows[-1] if rows else None}")
    time.sleep(0.5)                               # one request at a time, ~2/s max

print(f"\nHuman views, {s}-{e}")
for t, n in sorted(totals.items(), key=lambda kv: -kv[1]):
    print(f"{n:>9,}  {t}")
