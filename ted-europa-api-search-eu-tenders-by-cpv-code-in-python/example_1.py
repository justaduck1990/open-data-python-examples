# TED Europa API: Search EU Tenders by CPV Code in Python
# Full write-up: https://dev.to/justaduck_246c07523b5cd0d/ted-europa-api-search-eu-tenders-by-cpv-code-in-python-3jce

import requests

URL = "https://api.ted.europa.eu/v3/notices/search"

query = (
    "classification-cpv IN (33100000) "
    "AND notice-type IN (cn-standard) "
    "AND publication-date>=today(-14) "
    "SORT BY publication-number DESC"
)
body = {
    "query": query,
    "fields": [
        "publication-number", "notice-title", "buyer-name", "buyer-country",
        "classification-cpv", "publication-date", "deadline-receipt-tender-date-lot",
    ],
    "limit": 5,
    "page": 1,
}

r = requests.post(URL, json=body, timeout=60)
r.raise_for_status()
data = r.json()
print("total:", data["totalNoticeCount"])
for n in data["notices"]:
    title = n.get("notice-title", {})
    print(n["publication-number"], n["publication-date"], n.get("buyer-country"),
          (title.get("eng") or next(iter(title.values()), ""))[:90])
