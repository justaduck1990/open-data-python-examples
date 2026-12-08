# Wikidata SPARQL in Python: City Population and Country Without Duplicate Rows
# Full write-up: https://dev.to/justaduck_246c07523b5cd0d/wikidata-sparql-in-python-city-population-and-country-without-duplicate-rows-5al9

from collections import Counter

CAPITALS = """
SELECT ?city ?cityLabel ?population ?countryLabel WHERE {
  ?country wdt:P31 wd:Q6256 ;
           wdt:P36 ?city .
  ?city wdt:P1082 ?population .
  SERVICE wikibase:label { bd:serviceParam wikibase:language "en". }
}
"""

rows = run_sparql(CAPITALS)
print(len(rows), "rows,", len(Counter(r["city"] for r in rows)), "distinct cities")
for r in rows:
    if r["cityLabel"] in ("Hanoi", "Muscat"):
        print(f'  {r["cityLabel"]:<7} {int(r["population"]):>10,}  {r["countryLabel"]}')
