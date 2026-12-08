# Greenhouse Job Board API (plus Lever and Ashby): Get Every Open Job

Originally published on DEV: https://dev.to/justaduck_246c07523b5cd0d/greenhouse-job-board-api-plus-lever-and-ashby-get-every-open-job-168j

**Greenhouse, Lever and Ashby each publish a public job board API that returns a company's open jobs as JSON, and reading it needs no API key.** The endpoints are `boards-api.greenhouse.io/v1/boards/{board_token}/jobs`, `api.lever.co/v0/postings/{site}?mode=json` and `api.ashbyhq.com/posting-api/job-board/{board_name}`. For one or two companies, a plain HTTP GET is all you need; this post shows those calls first, then how to merge dozens of boards into one normalized, filtered feed.

If you are building a job board, tracking who is hiring, or feeding a sales tool with "companies hiring for X", this is the data behind most startup and tech careers pages. You do not need a headless browser or a proxy to read it.

> Disclosure: I built the Apify Actor used in the second half of this post.

## How do I find which ATS a company uses?

Open any job on the company's careers page. If the job page or the "Apply" link points to one of these hosts, you have the ATS and the company code:

| Careers URL | ATS | Company code |
|---|---|---|
| `boards.greenhouse.io/stripe` or `job-boards.greenhouse.io/airtable` | Greenhouse | `stripe`, `airtable` (the "board token") |
| `jobs.lever.co/palantir` (or `jobs.eu.lever.co/...` for Lever EU) | Lever | `palantir` (the "site", case-sensitive) |
| `jobs.ashbyhq.com/linear` | Ashby | `linear` (the "job board name") |

## What are the official Greenhouse, Lever and Ashby job board API endpoints?

These are the read endpoints each ATS documents for its public job boards. In my tests, all three returned HTTP 200 with no key and no login:

```bash
# Greenhouse Job Board API (content=true adds the description, department and office)
curl "https://boards-api.greenhouse.io/v1/boards/stripe/jobs?content=true"

# Lever Postings API (EU boards use api.eu.lever.co)
curl "https://api.lever.co/v0/postings/palantir?mode=json"

# Ashby Job Postings API (includeCompensation=true adds salary data)
curl "https://api.ashbyhq.com/posting-api/job-board/linear?includeCompensation=true"
```

Official docs:

- Greenhouse: [Job Board API](https://developers.greenhouse.io/job-board.html). Only the application submission endpoint needs Basic Auth; the docs also note that requests "may be rate limited".
- Lever: [Postings API on GitHub](https://github.com/lever/postings-api). An API key is only needed for the application POST; listing supports `skip` and `limit`, and the EU base URL is `api.eu.lever.co`.
- Ashby: [Job Postings API](https://developers.ashbyhq.com/docs/public-job-posting-api). It returns all currently published postings for the board; compensation is included when `includeCompensation=true`.

For one company, a few lines of `requests` and you are done.

## Why is it hard to combine Greenhouse, Lever and Ashby jobs?

Once you go beyond a handful of boards, the three APIs disagree on almost everything:

- **Dates mean different things.** Greenhouse gives `first_published`, Lever gives `createdAt` (when the posting was created in Lever), Ashby gives `publishedAt`.
- **Salary is shaped differently.** Lever has an optional `salaryRange` object with `currency`, `interval`, `min` and `max` (intervals like `per-year-salary`); Ashby nests salary inside compensation tiers with intervals like `1 YEAR` or `1 MONTH`; Greenhouse gives pay ranges in cents and **does not say whether an amount is per year or per hour** (the same board can list yearly salaries next to hourly intern pay).
- **Workplace type is missing on Greenhouse.** Lever and Ashby have a remote/hybrid/onsite field; Greenhouse has no standard one.
- **Descriptions are heavy and sometimes contain personal contact details.** One large company's board can be 15 MB of HTML, and job ads sometimes include a recruiter's personal email or phone number.
- **Rate limits.** Stay polite: about one request per second per ATS, and back off on HTTP 429.

None of this is hard, but it is a week of edge cases you probably did not want to own.

## How do I get all three ATSs in one normalized feed?

The [Greenhouse Jobs Scraper](https://apify.com/justaduck/greenhouse-lever-ashby-jobs) calls the same three official APIs on every run (nothing is cached) and returns one flat JSON item per job, with the same field names for all three ATSs. You can mix company codes and board URLs in one run:

```json
{
  "greenhouseCompanies": ["stripe"],
  "leverCompanies": ["palantir"],
  "ashbyCompanies": ["linear"],
  "jobBoardUrls": ["https://jobs.eu.lever.co/seb", "https://job-boards.greenhouse.io/airtable"],
  "maxItems": 500
}
```

## How do I filter jobs by remote, posting date and minimum salary?

All filters are optional: title keywords, location, workplace type, posted within N days and minimum yearly salary. Different filters are combined with AND, values inside one filter with OR, and **jobs that do not match are not returned and not charged**.

Here is a real run I recorded: remote or hybrid roles, posted in the last 365 days, with an advertised minimum of at least US$150,000 a year, across one Lever board and one Ashby board:

```json
{
  "leverCompanies": ["leverdemo"],
  "ashbyCompanies": ["linear"],
  "workplaceTypes": ["remote", "hybrid"],
  "postedWithinDays": 365,
  "minSalary": 150000,
  "salaryCurrency": "USD"
}
```

Result: Linear had 30 open jobs and **6 passed** the filters; all 10 jobs on the Lever demo board were filtered out (the yearly salaries there were 85,000 and 95,000, and the one 150,000 role was onsite). One of the six:

```json
{
  "ats": "ashby",
  "company": "linear",
  "jobId": "12f8f208-0b9c-4569-bb3d-41c8a197029e",
  "title": "Senior / Staff Product Engineer",
  "departments": ["Product"],
  "team": "Engineering",
  "employmentType": "FullTime",
  "workplaceType": "remote",
  "location": "North America",
  "publishedAt": "2026-03-04T02:08:44.483Z",
  "salaryMin": 240000,
  "salaryMax": 320000,
  "salaryCurrency": "USD",
  "salaryInterval": "1 YEAR",
  "salaryRanges": [
    { "min": 240000, "max": 320000, "currency": "USD", "interval": "1 YEAR", "label": "US Remote" }
  ],
  "descriptionText": "At Linear, we're building the product development system for teams and agents. …",
  "applyUrl": "https://jobs.ashbyhq.com/linear/12f8f208-0b9c-4569-bb3d-41c8a197029e/application",
  "sourceUrl": "https://jobs.ashbyhq.com/linear/12f8f208-0b9c-4569-bb3d-41c8a197029e"
}
```

How the salary filter decides, so you are never surprised:

- Yearly ranges are compared as they are; **monthly ranges are multiplied by 12** (4,500 per month counts as 54,000 per year). The output still shows the original monthly value.
- Ranges in another currency (no exchange-rate guessing), hourly/daily/weekly pay, ranges without a minimum, and all Greenhouse salaries (no pay period) are **not compared, so those jobs are left out** when `minSalary` is set.
- When `workplaceTypes` is set, Greenhouse jobs are left out, because Greenhouse has no standard workplace field. Values are never guessed: a missing value is `null`.

## How do I call it from Python?

Install the official client (`pip install apify-client`) and keep your token in an environment variable:

```python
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
```

Or with plain `curl`, which starts a run and returns the items when it finishes:

```bash
curl -X POST \
  "https://api.apify.com/v2/acts/justaduck~greenhouse-lever-ashby-jobs/run-sync-get-dataset-items" \
  -H "Authorization: Bearer $APIFY_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"ashbyCompanies": ["linear"], "workplaceTypes": ["remote"], "maxItems": 50}'
```

## How do I run it daily without duplicates?

In Apify Console, save your input as a task and add a schedule. Two things to know:

- The Actor does not remember earlier runs: every run returns all open jobs that match your filters (and charges for them). Use `postedWithinDays: 2` on a daily schedule to keep runs small.
- De-duplicate on `ats` + `company` + `jobId`. A job that disappears from today's results was taken down, which is often as useful a signal as a new one.

## How much does it cost, and what are the limits?

See the [Store page](https://apify.com/justaduck/greenhouse-lever-ashby-jobs) for the current price and limits. Skipped inputs, duplicates and filtered-out rows are not charged.

## FAQ

### Do you need an API key for the Greenhouse job board API?

No, not to read jobs. Greenhouse's [Job Board API docs](https://developers.greenhouse.io/job-board.html) say only the application submission endpoint requires Basic Auth; listing jobs is a plain GET to `boards-api.greenhouse.io/v1/boards/{board_token}/jobs`.

### Is the Lever postings API free, and what is its rate limit?

Reading postings needs no key; Lever's [Postings API docs](https://github.com/lever/postings-api) only require a key for the application POST. The only rate limit they publish is for applications (HTTP 429 above 2 application POSTs per second), so for reading, keep to about one request per second and back off on 429.

### Does Ashby have a public job board API?

Yes. `GET https://api.ashbyhq.com/posting-api/job-board/{JOB_BOARD_NAME}` returns all currently published postings for that board, and `includeCompensation=true` adds salary data ([Ashby docs](https://developers.ashbyhq.com/docs/public-job-posting-api)).

### How do I find a company's Greenhouse board token or Lever site name?

It is the path segment in the careers URL: `stripe` in `boards.greenhouse.io/stripe`, `palantir` in `jobs.lever.co/palantir`, `linear` in `jobs.ashbyhq.com/linear`. Lever site names are case-sensitive.

### Can I get salary data from these APIs?

Lever (optional `salaryRange`) and Ashby (compensation tiers with `includeCompensation=true`) return salary when the company publishes it. Greenhouse returns pay ranges only per job and without a pay period, so you cannot tell yearly from hourly without reading the text.

### Can I search all Greenhouse jobs without knowing the company?

Not with the official API: every endpoint is per board, so you need the company's code. This Actor also needs a code or board URL for each company; it does not look companies up by name.

## Wrap-up

If you only need one or two companies, call the official endpoints above directly. If you need dozens of boards in one consistent schema, with salary and remote filters applied before you pay, try the [Greenhouse Jobs Scraper on Apify](https://apify.com/justaduck/greenhouse-lever-ashby-jobs). The README there lists every field and how each ATS maps to it.

Which companies' boards would you track first, and which ATS should be next on the list?
