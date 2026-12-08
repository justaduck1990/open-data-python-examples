# SAM.gov Opportunities API in Python, Plus a No-Key CSV Option
# Full write-up: https://dev.to/justaduck_246c07523b5cd0d/samgov-opportunities-api-in-python-plus-a-no-key-csv-option-561c

import csv, io, urllib.request
from datetime import date, timedelta

URL = ("https://sam.gov/api/prod/fileextractservices/v1/api/download/"
       "Contract%20Opportunities/datagov/ContractOpportunitiesFullCSV.csv?privacy=Public")
NAICS_PREFIX = "5415"            # computer systems design and related services
SINCE = date.today() - timedelta(days=7)

req = urllib.request.Request(URL, headers={"User-Agent": "sam-csv-example/0.1"})
hits = []
with urllib.request.urlopen(req, timeout=60) as resp:
    reader = csv.DictReader(io.TextIOWrapper(resp, encoding="cp1252", newline=""))
    for row in reader:
        if date.fromisoformat(row["PostedDate"][:10]) < SINCE:
            break                # everything after this is older
        if row["NaicsCode"].startswith(NAICS_PREFIX):
            hits.append(row)

cols = ["NoticeId", "PostedDate", "Type", "Title", "Sol#", "Department/Ind.Agency",
        "NaicsCode", "SetASideCode", "ResponseDeadLine", "Link"]
with open("sam_5415_last7.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
    w.writeheader()
    w.writerows(hits)

print(len(hits), "notices with NAICS", NAICS_PREFIX + "*", "since", SINCE)
