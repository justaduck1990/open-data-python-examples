# Wikidata SPARQL in Python: City Population and Country Without Duplicate Rows
# Full write-up: https://dev.to/justaduck_246c07523b5cd0d/wikidata-sparql-in-python-city-population-and-country-without-duplicate-rows-5al9

import time
import requests

ENDPOINT = "https://query.wikidata.org/sparql"
HEADERS = {
    "User-Agent": "devto-example-script/1.0 (contact: you@example.com)",
    "Accept": "application/sparql-results+json",
}


def run_sparql(query, max_tries=4):
    """Run a SPARQL query on the Wikidata Query Service, return a list of dicts."""
    for attempt in range(max_tries):
        r = requests.get(ENDPOINT, params={"query": query},
                         headers=HEADERS, timeout=70)
        if r.status_code == 429:  # throttled: wait as long as the server says
            time.sleep(int(r.headers.get("Retry-After", 60)))
            continue
        r.raise_for_status()
        return [{k: v["value"] for k, v in b.items()}
                for b in r.json()["results"]["bindings"]]
    raise RuntimeError(f"still throttled after {max_tries} tries")


CITIES = """
SELECT ?city ?cityLabel ?population ?countryLabel WHERE {
  VALUES ?city { wd:Q1490 wd:Q1353 wd:Q174 wd:Q8673 wd:Q64 wd:Q172 }
  ?city wdt:P1082 ?population ;
        wdt:P17 ?country .
  SERVICE wikibase:label { bd:serviceParam wikibase:language "en". }
}
ORDER BY DESC(?population)
"""

for row in run_sparql(CITIES):
    qid = row["city"].rsplit("/", 1)[-1]
    print(f'{qid:<6} {row["cityLabel"]:<10} {int(row["population"]):>12,}  {row["countryLabel"]}')
