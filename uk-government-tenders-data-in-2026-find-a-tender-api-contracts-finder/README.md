# UK Government Tenders Data in 2026: Find a Tender API, Contracts Finder API, or a Ready-Made Tool?

Originally published on DEV: https://dev.to/justaduck_246c07523b5cd0d/uk-government-tenders-data-in-2026-find-a-tender-api-contracts-finder-api-or-a-ready-made-tool-5967

> Disclosure: I built one of the Apify Actors compared below (justaduck/uk-government-tenders).

If you need UK public sector tenders as data, there are two official sources and a handful of ready-made tools on top of them. This post compares them on what actually matters when you build a tender feed: which notices you get, how you filter, and what it costs per 1,000 notices.

## The two official sources

| | Find a Tender (FTS) | Contracts Finder (CF) |
|---|---|---|
| What it covers | Main UK service under the Procurement Act 2023 (higher-value notices) | Lower-value notices in England |
| Format | OCDS JSON | OCDS JSON (search) and daily CSV |
| API key | Not needed for reading published notices | Not needed |
| Docs | find-tender.service.gov.uk/Developer/Documentation | contractsfinder.service.gov.uk/apidocumentation |

Both publish Open Contracting Data Standard (OCDS) releases, so the fields line up (`tender`, `awards`, `buyer`, `parties`). A notice can appear in both services, and one procurement can produce several notices over time (planning, tender, award).

### One gotcha: the FTS `stages` filter

On 8 Dec 2026 we called the FTS release endpoint for 20 Nov 10:00–11:00 UTC. Without a filter it returned 17 notices (4 tagged `tender`, 7 tagged `award`). With `stages=tender` it returned 0, and with `stages=award` it returned 1: only notices under the old regulations came back. If you filter by stage, download the date range and filter on the OCDS release `tag` yourself.

Here is the download-then-filter version in Python (standard library only). It pages through `links.next` and keeps releases whose `tag` contains `tender`:

```python
import json
import urllib.parse
import urllib.request

URL = "https://www.find-tender.service.gov.uk/api/1.0/ocdsReleasePackages"
params = {
    "updatedFrom": "2026-11-20T10:00:00",
    "updatedTo": "2026-11-20T11:00:00",
    "limit": 100,
}

releases = []
url = URL + "?" + urllib.parse.urlencode(params)
while url:
    with urllib.request.urlopen(url, timeout=60) as resp:
        package = json.load(resp)
    releases += package["releases"]
    url = package.get("links", {}).get("next")

tenders = [r for r in releases if "tender" in r["tag"]]
print(f"{len(releases)} releases, {len(tenders)} tagged tender")
for r in tenders:
    t = r["tender"]
    print(r["ocid"], "|", r["buyer"]["name"], "|", t["title"][:60])
```

Output, run twice on 8 Dec 2026 with identical results:

```plaintext
17 releases, 4 tagged tender
ocds-h6vhtk-07c027 | Welwyn Hatfield Borough Council | WHC - Museum Service Review
ocds-h6vhtk-07c024 | Borough of Telford & Wrekin | Servicing & Response Maintenance of Pool & Spa Plant
ocds-h6vhtk-07c022 | Milton Keynes City Council | External Audit of Housing Benefit Assurance Process (HBAP), 
ocds-h6vhtk-077d50 | Oxfordshire County Council | I-4988: ECH - 6 Schemes (2027)
```

Contracts Finder has its own search endpoint (`/Published/Notices/OCDS/Search`, parameters `publishedFrom`, `publishedTo`, `stages`, `limit`, `cursor`). For the same hour, 20 Nov 10:00–11:00, it returned 3 releases on 8 Dec 2026 (2 tagged `award`, 1 tagged `planning`), all with `ocds-b5fd17-` identifiers.

## Ready-made tools (Apify Store, prices checked 2026-12-08)

Prices are per 1,000 notices on Apify's Free plan unless noted. "Both sources" means it reads FTS and CF in one run.

| Tool | Both sources | Price / 1,000 | Notes from its Store page |
|---|---|---|---|
| justaduck/uk-government-tenders (ours) | Yes | US$2.50 (+US$0.002 per run; US$1.75 on Gold) | Stage, keyword, CPV, region, value, buyer, SME-suitable filters; lots, awards and supplier names; only-new mode for schedules; buyer contacts off by default |
| neuton/uk-find-tender-notices-scraper | No (FTS only) | US$3.00 | Raw OCDS included |
| nefes-tools/uk-tenders | Yes | US$5.00 (+US$0.001 per run) | SME/VCSE and region filters, supplier Companies House numbers, only-new |
| workflowfoundry/uk-public-contracts | Yes | US$6.00 (+US$0.005 per run; one price on all plans) | De-duplicated feed across both sources, region/sector/value filters, new-only monitor |
| ciel_labs/uk-government-tenders-contracts-finder | Yes | US$8.00 (first 25 per run free) | Buyer contacts by default, OCDS de-duplication by ocid |
| neverempty/uk-tenders-scraper | Yes | US$10.00 | Merges notices of the same procurement into one row and merges FTS/CF duplicates |

What ours does **not** do, so you can pick honestly:
- One row is one notice. If you want one row per procurement (all its notices merged), neverempty and workflowfoundry do that.
- Supplier Companies House numbers are not looked up (nefes-tools does).

## Which should you use?

- **A one-off pull or a research dataset:** call the official APIs directly. They are free and need no key.
- **A daily feed into a sheet or CRM, filtered by region, value or SME-suitable:** a ready-made tool saves you the stage-tag gotcha, pagination and de-duplication across runs. On price per 1,000 notices, ours is the lowest of the six above on 2026-12-08.
- **You need merged procurement histories:** pay more for a tool that merges notices (neverempty, workflowfoundry).

Ours is [UK Government Tenders on Apify](https://apify.com/justaduck/uk-government-tenders). If you only need to know whether the FTS API wants a key, see [Find a Tender API Key: Do You Need One?](https://dev.to/justaduck_246c07523b5cd0d/find-a-tender-api-key-do-you-need-one-python-example-dmo).

Contains public sector information licensed under the Open Government Licence v3.0.
