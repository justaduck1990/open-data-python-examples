# Greenhouse Job Board API (plus Lever and Ashby): Get Every Open Job
# Full write-up: https://dev.to/justaduck_246c07523b5cd0d/greenhouse-job-board-api-plus-lever-and-ashby-get-every-open-job-168j

import os
from apify_client import ApifyClient

client = ApifyClient(os.environ["APIFY_TOKEN"])

run_input = {
    "greenhouseCompanies": ["stripe", "airtable"],
    "ashbyCompanies": ["linear"],
    "keywords": ["engineer"],
    "locations": ["Remote", "New York"],
    "postedWithinDays": 2,
}

run = client.actor("justaduck/greenhouse-lever-ashby-jobs").call(run_input=run_input)

for job in client.dataset(run["defaultDatasetId"]).iterate_items():
    print(job["ats"], job["company"], job["title"], job["location"], job["sourceUrl"])
