# TED Europa API: Search EU Tenders by CPV Code in Python
# Full write-up: https://dev.to/justaduck_246c07523b5cd0d/ted-europa-api-search-eu-tenders-by-cpv-code-in-python-3jce

import csv
import time
import requests

URL = "https://api.ted.europa.eu/v3/notices/search"
QUERY = ("classification-cpv IN (79530000) AND publication-date>=today(-30) "
         "SORT BY publication-number DESC")
FIELDS = ["publication-number", "notice-type", "publication-date", "buyer-name",
          "buyer-country", "classification-cpv", "deadline-receipt-tender-date-lot"]

def pick(value):
    """TED returns multilingual fields as {"eng": [...], "fra": [...]}; prefer English."""
    if isinstance(value, dict):
        value = value.get("eng") or next(iter(value.values()), None)
    if isinstance(value, list):
        return "; ".join(dict.fromkeys(str(v) for v in value))
    return value

rows, token = [], None
while True:
    body = {"query": QUERY, "fields": FIELDS, "limit": 250, "paginationMode": "ITERATION"}
    if token:
        body["iterationNextToken"] = token
    r = requests.post(URL, json=body, timeout=60)
    if r.status_code == 429:          # back off and retry the same page
        time.sleep(30)
        continue
    r.raise_for_status()
    data = r.json()
    rows += [{f: pick(n.get(f)) for f in FIELDS} for n in data["notices"]]
    token = data.get("iterationNextToken")
    if not data["notices"] or not token or len(rows) >= data["totalNoticeCount"]:
        break
    time.sleep(1)                      # stay far below TED's fair-usage limits

with open("translation_tenders.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=FIELDS)
    w.writeheader()
    w.writerows(rows)
print(f"total {data['totalNoticeCount']}, saved {len(rows)} rows")
