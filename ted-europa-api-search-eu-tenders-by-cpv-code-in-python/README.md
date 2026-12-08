# TED Europa API: Search EU Tenders by CPV Code in Python

Originally published on DEV: https://dev.to/justaduck_246c07523b5cd0d/ted-europa-api-search-eu-tenders-by-cpv-code-in-python-3jce

> Disclosure: I built the Apify Actor mentioned near the end of this post.

**Yes, TED (Tenders Electronic Daily) has a free public search API, and you do not need an API key to use it.** Send a `POST` to `https://api.ted.europa.eu/v3/notices/search` with an expert query such as `classification-cpv IN (72000000) AND publication-date>=today(-7)`, the fields you want, and a page size of up to 250. For more than one page, switch to `paginationMode: "ITERATION"` and follow `iterationNextToken`.

This post shows the exact request, a short Python script that pulls every notice for a CPV code into a CSV, the limits I hit while testing (all error messages are copied from real responses on 1 December 2026), and what to watch for in TED's multilingual JSON.

## What is the TED Search API endpoint, and does it need a key?

TED's [Search API documentation](https://docs.ted.europa.eu/api/latest/search.html) lists one endpoint, `POST /v3/notices/search` on `api.ted.europa.eu`, and says it "does not require authentication". There is a Swagger UI linked from that page if you want to click through the schema.

The request body has four parts you will use every time:

| Field | What it is |
|---|---|
| `query` | An expert query, the same language as TED's advanced search ([syntax help](https://ted.europa.eu/en/help/search-browse)) |
| `fields` | The notice fields you want back, e.g. `publication-number`, `buyer-name`, `classification-cpv` |
| `limit` | Notices per page, maximum 250 |
| `page` or `paginationMode` + `iterationNextToken` | How to get the next page (see below) |

The quickest test, from a terminal:

```bash
curl -s -X POST https://api.ted.europa.eu/v3/notices/search \
  -H "Content-Type: application/json" \
  -d '{"query": "classification-cpv IN (79530000) AND publication-date>=today(-30) SORT BY publication-number DESC",
       "fields": ["publication-number", "buyer-name", "buyer-country", "publication-date"],
       "limit": 1}'
```

## How do I search TED notices by CPV code in Python?

CPV (Common Procurement Vocabulary) codes are the 8-digit categories every EU tender is filed under: `33100000` is medical equipment, `79530000` translation services, `72000000` IT services. In the query you write `classification-cpv IN (...)`, and you can list several codes separated by spaces.

This script finds open contract notices (`cn-standard`) for medical equipment published in the last 14 days. It only needs `requests`:

```python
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
```

Output when I ran it on 1 December 2026:

```text
total: 1315
835214-2026 2026-12-01+01:00 ['POL'] Poland – Orthopaedic implants – Przetarg nieograniczony PN/76EP/11/2026 na dostawy endopro
835209-2026 2026-12-01+01:00 ['POL'] Poland – Laboratory reagents – NZP.271.191.2026 Postępowanie o udzielenie zamówienia publi
835207-2026 2026-12-01+01:00 ['FIN'] Finland – Vascular prostheses – Aortan stenttigraftit ja lisäosat
835203-2026 2026-12-01+01:00 ['ESP'] Spain – Catheters – material neuroradiología intervencionista_27SM0053P
835194-2026 2026-12-01+01:00 ['FRA'] France – Repair and maintenance services of medical equipment – PRESTATION DE MAINTENANCE
```

Two things to notice:

- **CPV search is hierarchical.** None of those five notices is filed under `33100000` itself; they use child codes such as orthopaedic implants or catheters. In my 14-day test (all notice types), 2,238 of 2,960 matching notices did not list `33100000` at all. That is usually what you want, but if you need an exact code only, filter the results afterwards.
- **Multilingual fields come back as objects keyed by language.** `notice-title` has an English version built by TED ("Country – CPV name – original title"), but fields like `buyer-name` often exist only in the original language, e.g. `{"deu": ["Sächsisches Staatsministerium für …"]}`. Always fall back to whatever language is present.

## How do I get more than 250 results from the TED API?

Two limits show up as soon as your query gets bigger. Both responses below are real:

```json
{"message":"Value (300) of parameter 'limit' exceeds maximum allowed value (250)",
 "error":{"type":"SEARCH_EXCEEDS_MAX_LIMIT","limit":300,"maxLimits":250}}

{"message":"Value (15250) of parameter 'Window size (page x limit)' exceeds maximum allowed value (15000)",
 "error":{"type":"SEARCH_WINDOW_TOO_WIDE","windowSize":15250,"maxResultWindow":15000}}
```

So `page`-based paging stops at 15,000 notices. Iteration mode avoids that window: send `"paginationMode": "ITERATION"` and pass back the `iterationNextToken` from each response. This script saves every translation-services notice from the last 30 days to a CSV:

```python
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
```

My run printed `total 52, saved 52 rows`: 34 contract notices (`cn-standard`), 12 award notices (`can-standard`), 5 award modifications and 1 prior information notice. First line of the CSV:

```text
833672-2026,cn-standard,2026-12-01+01:00,"Sächsisches Staatsministerium für Wirtschaft, Arbeit, Energie und Klimaschutz",DEU,79416000; 79416200; 79822500; 79340000; 79530000,2027-01-22+01:00
```

To check the loop on more than one page, I pointed the same script at `33100000` for 14 days: 2,960 notices in 12 pages, no duplicate publication numbers, about 51 seconds with the one-second pause. (The 429 branch never fired in my tests; it is there as a safety net.)

## What are TED's rate limits (fair usage policy)?

The API docs do not give a number, but TED's [fair usage policy](https://ted.europa.eu/en/news/fair-usage-policy-on-ted) lists "700 requests in the last minute" for HTTP requests and 600 notice views or downloads in under 6 minutes from one IP. The page does not say what happens when you exceed them. A one-second pause between pages keeps you at 60 requests a minute, well inside that.

The same page recommends using the API rather than the website pages. Reuse of the notices themselves is covered by the [TED legal notice](https://ted.europa.eu/en/legal-notice).

## Which query filters are most useful?

These all worked in my tests and can be combined with `AND`:

| Goal | Expert query fragment |
|---|---|
| CPV code (includes child codes) | `classification-cpv IN (72000000 48000000)` |
| Buyer country | `buyer-country IN (DEU AUT)` |
| Open calls only | `notice-type IN (cn-standard)` |
| Award notices (who won) | `notice-type IN (can-standard)` |
| Published in the last N days | `publication-date>=today(-7)` |
| Newest first | `SORT BY publication-number DESC` (at the end) |

Country codes in queries are three-letter ISO codes (`DEU`, `FRA`, `POL`). Dates come back with a time-zone suffix (`2026-12-01+01:00`), so strip it before comparing.

## What if I want this on a schedule, or without writing code?

There is a hosted version of this on Apify: [eu-ted-tenders](https://apify.com/justaduck/eu-ted-tenders). It runs on a schedule, needs no code, and exports CSV, JSON or Excel. See its Store page for the current price.

## FAQ

### Do I need an API key for the TED Search API?

No. The official docs say the Search API "does not require authentication". You only send a JSON `POST` to `https://api.ted.europa.eu/v3/notices/search`. There is no sign-up, token or header to add for searching published notices.

### What is the maximum page size of the TED API?

250 notices per request. A `limit` of 300 returns `SEARCH_EXCEEDS_MAX_LIMIT`. With page-based paging you also cannot go past 15,000 results (page × limit); use `paginationMode: "ITERATION"` with `iterationNextToken` to read everything a query matches.

### Does a parent CPV code also find child codes?

Yes. TED searches CPV codes hierarchically, so `33100000` also returns notices filed only under codes like `33127000`. In my 14-day test most matches (2,238 of 2,960) did not list the parent code. Filter afterwards if you need exact matches only.

### Can I get contract award winners from the TED API?

Yes. Search for award notices with `notice-type IN (can-standard)` and request the `winner-name` and `winner-country` fields. In my test, German IT award notices returned values like `{"deu": ["SoftwareOne Deutschland GmbH"]}`: exactly as published, keyed by language.

### How often is TED updated?

New notices appear on working days. TED's [API docs](https://docs.ted.europa.eu/api/latest/index.html) describe notices being exported in the afternoon and published on TED by 09:00 CET the next working day. A daily job that looks back two days and de-duplicates on publication number catches everything.

### Can I still use TED API v2?

For now. TED's [API docs](https://docs.ted.europa.eu/api/latest/index.html) say v2 "will remain supported until version 4 becomes available", but new code should target v3. Everything in this post uses `/v3/notices/search`, tested on 1 December 2026.

Which CPV codes do you track, and do you filter by deadline or by publication date?

Disclosure: I built the Apify Actor mentioned in this post.
