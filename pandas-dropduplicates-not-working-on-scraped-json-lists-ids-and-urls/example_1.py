# Pandas drop_duplicates Not Working on Scraped JSON? Lists, IDs and URLs
# Full write-up: https://dev.to/justaduck_246c07523b5cd0d/pandas-dropduplicates-not-working-on-scraped-json-lists-ids-and-urls-pi4

import pandas as pd

rows = [
    {"url": "https://www.example.com/jobs/101", "title": "Data Analyst", "jobId": 101, "tags": ["sql", "python"]},
    {"url": "https://www.example.com/jobs/101", "title": "Data Analyst", "jobId": 101, "tags": ["sql", "python"]},
    {"url": "https://www.example.com/jobs/102/", "title": "Backend Engineer ", "jobId": "102", "tags": ["go"]},
    {"url": "https://example.com/jobs/102?utm_source=feed", "title": "Backend Engineer", "jobId": 102, "tags": ["go"]},
    {"url": "http://WWW.EXAMPLE.COM/jobs/103#apply", "title": "Product Designer", "jobId": 103, "tags": []},
]
df = pd.DataFrame(rows)

try:
    df.drop_duplicates()
except TypeError as e:
    print("TypeError:", e)

print(len(df.drop_duplicates(subset=["url", "title", "jobId"])), "rows after subset dedup")
print(df["jobId"].map(type).value_counts().to_dict())
