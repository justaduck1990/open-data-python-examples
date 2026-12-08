# Find a Tender API Key: Do You Need One? (Python Example)
# Full write-up: https://dev.to/justaduck_246c07523b5cd0d/find-a-tender-api-key-do-you-need-one-python-example-dmo

import requests

CF = "https://www.contractsfinder.service.gov.uk/Published/Notices/OCDS/Search"
params = {"publishedFrom": "2026-11-30T00:00:00", "publishedTo": "2026-11-30T23:59:59",
          "stages": "tender", "limit": 100}
package = requests.get(CF, params=params, timeout=30).json()
for rel in package["releases"]:
    t = rel["tender"]
    print(rel["ocid"], "|", rel["buyer"]["name"], "|", t["title"], "|",
          t.get("value", {}).get("amount"), "| closes", t.get("tenderPeriod", {}).get("endDate"))
