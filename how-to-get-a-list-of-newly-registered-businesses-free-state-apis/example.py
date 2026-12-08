# How to Get a List of Newly Registered Businesses (Free State APIs)
# Full write-up: https://dev.to/justaduck_246c07523b5cd0d/how-to-get-a-list-of-newly-registered-businesses-free-state-apis-2738

import os
from apify_client import ApifyClient

client = ApifyClient(os.environ["APIFY_TOKEN"])

run = client.actor("justaduck/secretary-of-state-business-search").call(run_input={
    "states": ["CO", "CT"],
    "registeredWithinDays": 14,
    "entityTypes": ["DLLC", "LLC"],
    "maxItems": 5000,
})

seen = set()  # load this from your database in real use
for biz in client.dataset(run["defaultDatasetId"]).iterate_items():
    key = (biz["state"], biz["registryNumber"])
    if key in seen:
        continue
    seen.add(key)
    print(biz["registrationDate"], biz["state"], biz["name"], biz["principalCity"])
