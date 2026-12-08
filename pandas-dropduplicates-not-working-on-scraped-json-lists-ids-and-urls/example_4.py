# Pandas drop_duplicates Not Working on Scraped JSON? Lists, IDs and URLs
# Full write-up: https://dev.to/justaduck_246c07523b5cd0d/pandas-dropduplicates-not-working-on-scraped-json-lists-ids-and-urls-pi4

from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode

TRACKING = {"utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content", "gclid", "fbclid"}

def url_key(u):
    p = urlsplit(u.strip())
    host = p.netloc.lower()
    if host.startswith("www."):
        host = host[4:]
    path = p.path.rstrip("/") or "/"
    query = urlencode(sorted((k, v) for k, v in parse_qsl(p.query) if k.lower() not in TRACKING))
    return urlunsplit(("https", host, path, query, ""))

df["url_key"] = df["url"].map(url_key)
df["jobId"] = df["jobId"].astype(str)
df["title"] = df["title"].str.strip()
clean = df.drop_duplicates(subset="url_key").drop(columns="_key")
print(clean[["url_key", "title", "jobId"]].to_string(index=False))
