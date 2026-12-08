# Wikidata SPARQL in Python: City Population and Country Without Duplicate Rows
# Full write-up: https://dev.to/justaduck_246c07523b5cd0d/wikidata-sparql-in-python-city-population-and-country-without-duplicate-rows-5al9

API = "https://www.wikidata.org/w/api.php"
ids = ["Q1490", "Q1353", "Q174", "Q8673", "Q64", "Q172"]

r = requests.get(API, headers=HEADERS, timeout=30, params={
    "action": "wbgetentities", "ids": "|".join(ids),  # up to 50 IDs per call
    "props": "labels|claims", "languages": "en", "format": "json",
})
r.raise_for_status()


def best_values(claims, prop):
    """Same rule as wdt: preferred statements if any, else normal ones."""
    stmts = [s for s in claims.get(prop, []) if s["rank"] != "deprecated"]
    preferred = [s for s in stmts if s["rank"] == "preferred"]
    return [s["mainsnak"].get("datavalue", {}).get("value") for s in preferred or stmts]


for qid, ent in r.json()["entities"].items():
    pops = best_values(ent["claims"], "P1082")
    countries = best_values(ent["claims"], "P17")
    print(f'{ent["labels"]["en"]["value"]:<10} {len(ent["claims"]["P1082"]):>2} statements -> '
          f'{[int(p["amount"]) for p in pops]}  {[c["id"] for c in countries]}')
