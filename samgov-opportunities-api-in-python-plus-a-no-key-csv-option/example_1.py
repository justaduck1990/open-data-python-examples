# SAM.gov Opportunities API in Python, Plus a No-Key CSV Option
# Full write-up: https://dev.to/justaduck_246c07523b5cd0d/samgov-opportunities-api-in-python-plus-a-no-key-csv-option-561c

import json
import os
import urllib.parse
import urllib.request

params = {
    "api_key": os.environ["SAM_API_KEY"],
    "postedFrom": "11/25/2026",   # MM/dd/yyyy, required
    "postedTo": "12/01/2026",     # required, at most 1 year after postedFrom
    "ncode": "541512",            # NAICS code
    "limit": 100,                 # max 1000
    "offset": 0,
}
url = "https://api.sam.gov/opportunities/v2/search?" + urllib.parse.urlencode(params)
with urllib.request.urlopen(url, timeout=60) as resp:
    data = json.load(resp)

print(data["totalRecords"])
# "opportunitiesData" is the list key in the docs' example response;
# print(data.keys()) if your response differs
for opp in data["opportunitiesData"]:
    print(opp["noticeId"], opp["type"], opp["title"])
