# How to Get a List of Newly Registered Businesses (Free State APIs)

Originally published on DEV: https://dev.to/justaduck_246c07523b5cd0d/how-to-get-a-list-of-newly-registered-businesses-free-state-apis-2738

**To get a list of newly registered businesses, go to the source: the state's Secretary of State business registry.** Colorado, Connecticut and Oregon publish theirs as public-domain open data with a free API (Socrata SODA), so you can query "every LLC registered since date X" with one HTTP request. Expect a lag: new registrations usually show up a few days late, so query the last 14 days on a weekly schedule rather than "yesterday".

A brand-new LLC needs a bank account, insurance, a bookkeeper, a website and a dozen other things in its first months. That makes a list of newly registered businesses useful for B2B sales, and also for KYB checks and local market research. This post shows the raw API first, then how I turn those three states into one weekly feed.

> Disclosure: I built the Apify Actor used in the second half of this post.

## Which states publish new business registrations as open data?

Colorado, Connecticut and Oregon publish their registries on Socrata-based open-data portals (the SODA API), under a public-domain license:

| State | Official dataset | Coverage | Updated |
|---|---|---|---|
| Colorado | [Business Entities in Colorado](https://data.colorado.gov/d/4ykn-tg5h) | All entities registered since 1864 (about 3.1 million) | Daily |
| Connecticut | [Connecticut Business Registry - Business Master](https://data.ct.gov/d/n7gp-d28j) | All entities (about 1.3 million) | Daily |
| Oregon | [New Businesses Registered Last Month](https://data.oregon.gov/d/esjy-u4fc) | Only the previous calendar month (8,238 businesses registered 1–30 October 2026) | Monthly |

These are the three states this post (and the Actor below) covers; other states have their own search sites, but I have not built or tested them.

## How do I query a Secretary of State registry API directly?

For a single state, you can hit the SODA endpoint yourself. Colorado's newest entities, newest first:

```bash
curl -G "https://data.colorado.gov/resource/4ykn-tg5h.json" \
  --data-urlencode "\$select=entityid,entityname,entitytype,entitystatus,entityformdate,principalcity" \
  --data-urlencode "\$where=entityformdate >= '2026-11-16T00:00:00'" \
  --data-urlencode "\$order=entityformdate DESC" \
  --data-urlencode "\$limit=50"
```

No key is needed for light use. Per Socrata's [app token docs](https://dev.socrata.com/docs/app-tokens.html), requests without a token share a lower per-IP throttling limit, and a free app token gives you your own pool. The `$where`, `$order` and `$limit` syntax is documented in the [SoQL query docs](https://dev.socrata.com/docs/queries/). If one state is all you need, you are done.

## Why is it fiddly to combine new business filings across states?

As soon as you add a second state, you are maintaining three integrations:

- **Every state has its own column names and values.** Colorado calls a domestic LLC `DLLC`; Connecticut says `LLC`; Oregon says `DOMESTIC LIMITED LIABILITY COMPANY`. Oregon's monthly list has no status field at all.
- **"Newest" is not "today".** Registrations show up days late. On 2026-11-22 the newest dates were 2026-11-20 (Colorado) and 2026-11-21 (Connecticut). On 2026-11-28, during Thanksgiving week, Colorado was 7 days behind. A naive "registered yesterday" query silently misses businesses.
- **Placeholder values.** Connecticut uses `0001-01-01` as a placeholder date in some records.
- **The data names real people.** Registered agents and, in Oregon, members and managers are in the records, and some of the addresses are homes. You need to decide what you actually store.

## How do I get newly registered LLCs from all three states in one feed?

The [Secretary of State Business Search](https://apify.com/justaduck/secretary-of-state-business-search) Actor reads those three official APIs live on every run and returns one output format for all of them. Input for "everything registered in Connecticut in the last 4 days":

```json
{
  "states": ["CT"],
  "registeredWithinDays": 4
}
```

When I recorded this on 2026-11-22 it returned **343 businesses**: 304 LLCs, 25 `Stock` corporations and 13 `Non-Stock`, mostly `Active` (326), with 14 `Rejected`. One item:

```json
{
  "state": "CT",
  "registryNumber": "3542933",
  "name": "LC MUNOZ LLC",
  "entityType": "LLC",
  "status": "Active",
  "registrationDate": "2026-11-20",
  "jurisdiction": "Connecticut",
  "principalCity": "New Haven",
  "principalState": "CT",
  "principalPostalCode": "06511-2739",
  "principalCountry": "United States",
  "principalStreetAddress": null,
  "registeredAgents": null,
  "officers": null,
  "stateFields": {
    "subStatus": "Annual report due",
    "naicsCode": "Residential Remodelers (236118)",
    "naicsSubCode": null,
    "domesticOrForeign": "Domestic",
    "dissolutionDate": null,
    "annualReportDueDate": "2027-03-31",
    "beganTransactingInCt": null
  },
  "sourceUrl": "https://data.ct.gov/resource/n7gp-d28j.json?accountnumber=3542933"
}
```

Connecticut's NAICS code is handy: it lets you keep only remodelers, food businesses or whatever industry you sell to.

## How do I filter new businesses by city, ZIP code or industry keyword?

Filters combine with AND; values inside one filter with OR. A few real runs from my recorded samples:

- **New companies in one city:** `{"states": ["CO"], "cities": ["boulder"], "registeredWithinDays": 14}` returned 133 businesses.
- **One industry keyword across all three states:** `{"states": ["CO", "CT", "OR"], "nameKeywords": ["coffee"], "registeredFrom": "2026-10-01", "registeredTo": "2026-10-31"}` returned 38 (Colorado 14, Connecticut 7, Oregon 17), for example `Rocosa Coffee Roasters LLC` in Lakewood, CO and `BLONDIES COFFEE SHOP AND BAKERY LLC` in Eugene, OR.
- **A ZIP code:** `{"states": ["OR"], "postalCodes": ["97209"]}` returned 61 Portland businesses from Oregon's latest monthly list.

You can also filter by `entityTypes` (each state's official values, such as `DLLC` in Colorado) and `statuses`.

### People are opt-in

By default you get the business and its city, state and ZIP only; `principalStreetAddress`, `registeredAgents` and `officers` are `null`. Turn on `includePeople` and you also get the registered agent's name and type, Oregon officer/member names with their role, and the principal business street line.

Even with it on, the Actor never returns individual people's street addresses (an individual registered agent gets city, state and ZIP only), mailing addresses, emails or phone numbers. The records are official public data, but if you use them for outreach, you are responsible for following privacy and anti-spam rules.

## How do I schedule a weekly new-LLC list in Python?

```python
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
```

Or with `curl`:

```bash
curl -X POST \
  "https://api.apify.com/v2/acts/justaduck~secretary-of-state-business-search/run-sync-get-dataset-items" \
  -H "Authorization: Bearer $APIFY_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"states": ["CO"], "registeredWithinDays": 14, "cities": ["Denver", "Boulder"], "maxItems": 500}'
```

**Why 14 days and not "yesterday"?** Because of the publishing lag above. The setup I recommend is a **weekly schedule with `registeredWithinDays: 14`** for Colorado and Connecticut, then de-duplicate on `state` + `registryNumber`. The overlap costs a little more, but late-published businesses are still caught. For Oregon, run once a month after the state publishes the previous month. The run log tells you the newest registration date in each state's dataset every time.

## How much does it cost, and what are the limits?

See the [Store page](https://apify.com/justaduck/secretary-of-state-business-search) for the current price and limits. Searches with no results cost nothing.

## FAQ

### How do I find newly registered businesses for free?

Query the state registry's open-data API directly. In Colorado and Connecticut the full registry is a public-domain Socrata dataset updated daily, so filtering by formation date (for example `entityformdate` in Colorado) gives you the newest businesses at no cost.

### Is there a Secretary of State business search API?

There is no single national one; each state runs its own registry. Colorado, Connecticut and Oregon expose theirs through the Socrata SODA API on [data.colorado.gov](https://data.colorado.gov/d/4ykn-tg5h), [data.ct.gov](https://data.ct.gov/d/n7gp-d28j) and [data.oregon.gov](https://data.oregon.gov/d/esjy-u4fc).

### Is there a Colorado Secretary of State API?

Yes, in the form of the open dataset "Business Entities in Colorado" (`4ykn-tg5h`) on data.colorado.gov. It covers all entities registered since 1864 (about 3.1 million) and is updated daily; query it at `https://data.colorado.gov/resource/4ykn-tg5h.json`.

### Why don't yesterday's new LLCs show up yet?

The states publish with a delay. In my samples the newest Colorado and Connecticut dates were one to two days behind on 2026-11-22, and Colorado was 7 days behind on 2026-11-28 during Thanksgiving week. A 14-day window on a weekly schedule, de-duplicated by registry number, catches late records.

### Do I need an app token to use these open-data APIs?

No, not for light use. Without a token, requests share a lower per-IP throttling limit; a free Socrata app token gives you your own pool ([Socrata docs](https://dev.socrata.com/docs/app-tokens.html)).

### Can I get the owners' emails or phone numbers?

Not from this Actor: it never returns emails, phone numbers, mailing addresses or individual people's street addresses. Registered agent and officer names are available only when you turn on `includePeople`.

## Wrap-up

If you need one state occasionally, the SODA query above is enough. If you want Colorado, Connecticut and Oregon in one schema, with filters and a weekly schedule, try the [Secretary of State Business Search on Apify](https://apify.com/justaduck/secretary-of-state-business-search). The README lists every field and each state's official entity types and statuses.

What would you do first with a weekly list of new companies in your area?
