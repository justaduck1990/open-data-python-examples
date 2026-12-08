# How to Find the Most Cited Papers on a Topic with Python and the OpenAlex API

Originally published on DEV: https://dev.to/justaduck_246c07523b5cd0d/how-to-find-the-most-cited-papers-on-a-topic-with-python-and-the-openalex-api-mh9

> Disclosure: I built the Apify Actor mentioned near the end of this post.

**To find the most cited papers on a topic, query the free OpenAlex works API with `sort=cited_by_count:desc`, search the title (`filter=title.search:<topic>`) rather than the full text, and add `publication_year` or `type` filters to narrow it.** One request returns the top 100. Then merge the records that are the same paper twice (an arXiv preprint and the published version), and remember the counts are OpenAlex's own, not Google Scholar's.

Everything below runs on Python's standard library with no API key. I ran each script on 2026-12-04; the outputs are pasted as they came out. Counts change daily, so yours will differ slightly.

## Why does my "most cited" list have papers that are off topic?

Because the plain `search=` parameter matches titles, abstracts **and full text**. The [OpenAlex search docs](https://help.openalex.org/api/searching/) say so directly. Sort that by citations and the top is filled with famous papers that merely mention your topic somewhere.

Here is the same topic, both ways, limited to reviews:

```python
import json
import urllib.parse
import urllib.request

HEADERS = {"User-Agent": "paper-search-example/0.1 (you@example.com)"}

def top_works(params, n=3):
    params = {**params, "sort": "cited_by_count:desc", "per_page": n,
              "select": "display_name,publication_year,cited_by_count"}
    url = "https://api.openalex.org/works?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    print(f"{data['meta']['count']:,} matches")
    for w in data["results"]:
        print(f"  {w['cited_by_count']:>6}  {w['publication_year']}  {w['display_name'][:70]}")

print("search=")
top_works({"search": "intermittent fasting", "filter": "type:review"})
print("title.search")
top_works({"filter": "title.search:intermittent fasting,type:review"})
```

Output (2026-12-04):

```plaintext
search=
45,247 matches
   17875  2013  The Hallmarks of Aging
   13436  2005  Diagnosis and Management of the Metabolic Syndrome: An American Heart 
    9900  2009  CHARMM: The biomolecular simulation program
title.search
470 matches
    1888  2019  Effects of Intermittent Fasting on Health, Aging, and Disease
    1417  2016  Impact of intermittent fasting on health and disease processes
    1008  2017  Metabolic Effects of Intermittent Fasting
```

A molecular simulation program is not what anyone means by "the most cited review on intermittent fasting". With relevance sorting you rarely notice this, because the best matches come first. Sorting by citations removes that safety net.

The middle ground is `title_and_abstract.search`, which skips full text. For this topic it found 1,293 reviews, and its top results were mostly on topic. Use it when important papers might not say the topic in the title. For a short exact phrase, put it in double quotes: the docs say quoted phrases of up to four words keep their stop words in title and abstract searches.

## How do I get the top cited papers on a topic in Python?

One filtered, sorted request is enough for a "top N" list, since you never need to page past the first 100. This script adds optional year and type filters, merges duplicate records (next section), and writes a CSV:

```python
import csv
import json
import re
import urllib.parse
import urllib.request

API = "https://api.openalex.org/works"
HEADERS = {"User-Agent": "paper-search-example/0.1 (you@example.com)"}

def most_cited(topic, years=None, work_type=None, n=20, field="title.search"):
    filters = [f"{field}:{topic}"]
    if years:
        filters.append(f"publication_year:{years}")      # e.g. "2014-2016" or "2023"
    if work_type:
        filters.append(f"type:{work_type}")              # e.g. "review", "article"
    params = {
        "filter": ",".join(filters),
        "sort": "cited_by_count:desc",
        "per_page": 100,                                 # documented maximum per page
        "select": "id,doi,display_name,publication_year,type,cited_by_count",
    }
    req = urllib.request.Request(f"{API}?{urllib.parse.urlencode(params)}", headers=HEADERS)
    with urllib.request.urlopen(req, timeout=60) as r:
        data = json.load(r)

    # The same paper can appear twice (preprint + published version).
    # Keep the higher-cited record per normalized title and note the other one.
    best = {}
    for w in data["results"]:
        key = re.sub(r"[^a-z0-9]", "", (w["display_name"] or "").lower())
        if key in best:
            best[key]["also"].append(f"{w['type']} {w['doi']} ({w['cited_by_count']})")
            continue
        best[key] = {**w, "also": []}
    rows = list(best.values())[:n]
    return data["meta"]["count"], rows

total, rows = most_cited("image recognition", years="2014-2016", n=8)
print(f"{total:,} matching works; top {len(rows)} after merging duplicates")
for w in rows:
    print(f"{w['cited_by_count']:>7}  {w['publication_year']}  {w['type']:<16} {w['display_name'][:60]}")
    for other in w["also"]:
        print(f"{'':>15}also: {other}")

with open("most_cited.csv", "w", newline="") as f:
    out = csv.writer(f)
    out.writerow(["cited_by_count", "year", "type", "title", "doi", "duplicates"])
    for w in rows:
        out.writerow([w["cited_by_count"], w["publication_year"], w["type"],
                      w["display_name"], w["doi"], "; ".join(w["also"])])
```

Output (2026-12-04):

```plaintext
3,088 matching works; top 8 after merging duplicates
 292602  2016  conference-paper Deep Residual Learning for Image Recognition
               also: preprint https://doi.org/10.48550/arxiv.1512.03385 (17963)
 114702  2014  conference-paper Very Deep Convolutional Networks for Large-Scale Image Recog
               also: article None (26580)
   4981  2015  article          Siamese Neural Networks for One-shot Image Recognition
   3873  2016  article          An End-to-End Trainable Neural Network for Image-Based Seque
   2673  2016  article          Deep Neural Networks Based Recognition of Plant Diseases by 
   1283  2016  article          Automated Melanoma Recognition in Dermoscopy Images via Very
    798  2016  preprint         COCO-Text: Dataset and Benchmark for Text Detection and Reco
    692  2015  conference-paper Image based Static Facial Expression Recognition with Multip
```

A few notes on the parameters:

- `per_page` goes from 1 to 100. The [paging docs](https://help.openalex.org/api/paging/) say 200 still works as legacy behavior but will be removed, so do not build on it.
- `select` trims each record to the fields you need, which makes the response much smaller.
- `publication_year` takes a single year or a range like `2014-2016`. `type` takes OpenAlex work types such as `article`, `review`, `preprint` and `conference-paper`.
- Commas separate filters, so a topic with a comma in it will break the filter. Replace commas with spaces first.

## Why does the same paper show up twice?

OpenAlex sometimes keeps the arXiv preprint and the published version as two separate works. In the run above, *Deep Residual Learning for Image Recognition* appears as the CVPR conference paper (292,602 citations) and as the arXiv preprint (17,963). Without merging, that one paper would take two slots in a top-10 list.

Matching on DOI does not help here, because the two records have different DOIs. The script matches on the title with case and punctuation removed, keeps the higher-cited record, and lists the other copy in a `duplicates` column. That is a rough rule. Two different papers can share a title (rare in a top-100 list, but possible), and a title changed between preprint and journal version will not match. Look at the `duplicates` column before you publish a list.

Citations split across the two records, too. If you want one number per paper, adding the two is closer to the real count than either alone, but some citations may be counted on both, so treat the sum as an upper bound.

## Is `publication_year` the year the paper first came out?

Not always. When OpenAlex merges a preprint into a later journal version, the work carries the journal's year. On 2026-12-04, *A Survey of Large Language Models*, which first appeared on arXiv in 2023, was listed as a 2026 journal version (DOI `10.1007/s11704-026-60308-3`, 9,144 citations). A filter of `publication_year:2023` would leave it out of "the most cited LLM papers of 2023".

So for "most cited papers from year X", check the top results by hand, or widen the range by a year or two and look at the arXiv ID or DOI.

## How far can I page without an API key?

For a top-N list you only need page 1. For bigger pulls, here is what I saw without a key on 2026-12-01:

- `page=2`, `page=3` and so on work. The API returns the first 10,000 results that way (`page × per_page` cannot exceed 10,000).
- `cursor=*` returns the first page, but following `next_cursor` returned HTTP 401 with the message `API key required for cursor paging`.

Each `title.search` request costs US$0.001 against the keyless daily budget of US$0.10, according to the response headers (`X-RateLimit-Cost-USD: 0.001`). That is about 100 searches a day, shared with everyone on your IP address. Budgets and keys are covered in more detail in the OpenAlex docs; I did not test with a key, and I did not hit a 429 or an exhausted budget while writing this.

## Why are the citation counts different from Google Scholar?

Each index counts citations from its own set of sources, so OpenAlex, Google Scholar, Scopus and Web of Science will give different numbers for the same paper. I did not compare them for this post. Counts also change daily, so your output will not match mine exactly. If you publish a ranking, say which index and which date it came from.

## What if I need this on a schedule or without writing code?

There is a hosted version of this on Apify: [openalex-arxiv-papers](https://apify.com/justaduck/openalex-arxiv-papers). It runs on a schedule, needs no code, and exports CSV, JSON or Excel. See its Store page for the current price.

## FAQ

### How do I find the most cited papers on a topic for free?
Call `https://api.openalex.org/works?filter=title.search:<topic>&sort=cited_by_count:desc&per_page=100`. It needs no account or API key. The first page holds the 100 most cited works whose titles match. Add `publication_year:` and `type:` to the same `filter`, separated by commas.

### What is the difference between `search` and `title.search` in OpenAlex?
`search=` matches titles, abstracts and full text, so a highly cited paper that only mentions your topic will rank near the top when you sort by citations. `title.search` matches titles only. `title_and_abstract.search` sits in between. All three cost the same against the daily budget.

### How do I find the most cited review articles on a topic?
Add `type:review` to the filter, for example `filter=title.search:intermittent fasting,type:review&sort=cited_by_count:desc`. On 2026-12-04 that returned 470 reviews, led by a 2019 review with 1,888 citations.

### Why does a famous paper appear twice in OpenAlex?
OpenAlex sometimes stores the arXiv preprint and the published version as two works with different DOIs and split citation counts. Merge them by normalized title, keep the higher-cited one, and check the merged pairs by hand.

### Can I get more than 100 results without an OpenAlex key?
Yes, up to 10,000, using `page=2`, `page=3` and so on with `per_page=100`. Cursor paging past the first page returned HTTP 401 without a key in my test. Each search request uses part of the US$0.10 keyless daily budget.

### Are OpenAlex citation counts the same as Google Scholar's?
No. Every index counts from its own sources, so the numbers differ, and they change daily. State the source and date when you publish a ranking.

Which do you trust more for "most cited" lists in your field: OpenAlex, Google Scholar, or something else? I would like to know where the gaps show up.

Disclosure: I built the Apify Actor mentioned in this post.
