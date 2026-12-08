# Wikidata SPARQL in Python: City Population and Country Without Duplicate Rows
# Full write-up: https://dev.to/justaduck_246c07523b5cd0d/wikidata-sparql-in-python-city-population-and-country-without-duplicate-rows-5al9

CAPITALS_FULL = """
SELECT ?city ?cityLabel ?countryLabel ?population ?date ?rank WHERE {
  ?country wdt:P31 wd:Q6256 ;
           wdt:P36 ?city .
  FILTER NOT EXISTS { ?country wdt:P576 ?dissolved }
  ?city p:P1082 ?statement .
  ?statement ps:P1082 ?population ;
             wikibase:rank ?rank .
  FILTER(?rank != wikibase:DeprecatedRank)
  OPTIONAL { ?statement pq:P585 ?date }
  SERVICE wikibase:label { bd:serviceParam wikibase:language "en". }
}
"""


def sort_key(row):
    preferred = row["rank"].endswith("#PreferredRank")
    return (preferred, row.get("date", ""))  # preferred first, then newest date


best = {}
for row in run_sparql(CAPITALS_FULL):
    key = (row["city"], row["countryLabel"])
    if key not in best or sort_key(row) > sort_key(best[key]):
        best[key] = row

print(len(best), "city/country pairs,", len({k[0] for k in best}), "distinct cities")
for row in sorted(best.values(), key=lambda r: r["cityLabel"]):
    if row["cityLabel"] in ("Hanoi", "Lomé", "Muscat", "Copenhagen"):
        print(f'  {row["cityLabel"]:<10} {int(float(row["population"])):>10,}  '
              f'{row.get("date", "")[:10]:<10}  {row["countryLabel"]}')
