# Pandas drop_duplicates Not Working on Scraped JSON? Lists, IDs and URLs
# Full write-up: https://dev.to/justaduck_246c07523b5cd0d/pandas-dropduplicates-not-working-on-scraped-json-lists-ids-and-urls-pi4

import json

def row_key(row, ignore=()):
    d = {k: v for k, v in row.items() if k not in ignore}
    return json.dumps(d, sort_keys=True, ensure_ascii=False, default=str)

df["_key"] = [row_key(r) for r in df.to_dict("records")]
print(len(df.drop_duplicates(subset="_key")), "rows after whole-row dedup")
