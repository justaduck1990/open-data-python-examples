# Pandas drop_duplicates Not Working on Scraped JSON? Lists, IDs and URLs
# Full write-up: https://dev.to/justaduck_246c07523b5cd0d/pandas-dropduplicates-not-working-on-scraped-json-lists-ids-and-urls-pi4

import json
import urllib.request
import pandas as pd

def dataset_items(dataset_id, token=None):
    url = f"https://api.apify.com/v2/datasets/{dataset_id}/items?format=json&clean=true"
    req = urllib.request.Request(url)
    if token:  # needed for private datasets
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)

frames = []
for ds in ["knjG69HLEYFoQcTTT", "XYhmJmrqYKJ1f4HSD"]:  # run 1, then run 2
    part = pd.DataFrame(dataset_items(ds))
    part["datasetId"] = ds
    frames.append(part)
    print(ds, len(part), "items")

merged = pd.concat(frames, ignore_index=True)
unique = merged.drop_duplicates(subset="url", keep="first")
print(len(merged), "read,", len(unique), "unique")
print(unique[["url", "title", "datasetId"]].to_string(index=False))
