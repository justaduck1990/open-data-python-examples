# Wikipedia Pageviews API in Python: Daily Views for a List of Articles
# Full write-up: https://dev.to/justaduck_246c07523b5cd0d/wikipedia-pageviews-api-in-python-daily-views-for-a-list-of-articles-3h50

def category_articles(category, lang="en"):
    """Articles (namespace 0) directly in a category, following continuation."""
    params = {"action": "query", "list": "categorymembers", "cmtitle": f"Category:{category}",
              "cmnamespace": 0, "cmlimit": "max", "format": "json", "formatversion": 2}
    titles = []
    while True:
        d = get_json(f"https://{lang}.wikipedia.org/w/api.php?" + urlencode(params))
        titles += [m["title"] for m in d["query"]["categorymembers"]]
        if "continue" not in d:
            return titles
        params.update(d["continue"])


for t in category_articles("Moons of Mars"):
    rows = daily_views(t, "20261101", "20261129")
    print(f"{sum(v for _, v in rows):>7,}  {t}")
    time.sleep(0.5)
