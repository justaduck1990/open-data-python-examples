# SAM.gov Opportunities API in Python, Plus a No-Key CSV Option
# Full write-up: https://dev.to/justaduck_246c07523b5cd0d/samgov-opportunities-api-in-python-plus-a-no-key-csv-option-561c

import csv
import io
import urllib.request
from collections import Counter

URL = ("https://sam.gov/api/prod/fileextractservices/v1/api/download/"
       "Contract%20Opportunities/datagov/ContractOpportunitiesFullCSV.csv?privacy=Public")

req = urllib.request.Request(URL, headers={"User-Agent": "sam-csv-example/0.1"})
with urllib.request.urlopen(req, timeout=60) as resp:   # follows the 303 to S3
    print("Last-Modified:", resp.headers.get("Last-Modified"))
    reader = csv.DictReader(io.TextIOWrapper(resp, encoding="cp1252", newline=""))
    print("columns:", len(reader.fieldnames))

    newest, rows = None, []
    for row in reader:
        day = row["PostedDate"][:10]       # "2026-11-29 21:28:02" -> "2026-11-29"
        newest = newest or day
        if day != newest:                  # newest first: the next day starts here
            break
        rows.append(row)

print("newest day:", newest, "notices:", len(rows))
print(Counter(r["Type"] for r in rows).most_common(5))
for r in rows[:3]:
    print(r["NoticeId"], "|", r["Type"], "|", r["NaicsCode"], "|", r["Title"][:60])
