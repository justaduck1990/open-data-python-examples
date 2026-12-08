# Pandas drop_duplicates Not Working on Scraped JSON? Lists, IDs and URLs
# Full write-up: https://dev.to/justaduck_246c07523b5cd0d/pandas-dropduplicates-not-working-on-scraped-json-lists-ids-and-urls-pi4

pay = pd.DataFrame({"salary": [{"min": 50, "max": 70}, {"max": 70, "min": 50}]})
print(len(pay.astype(str).drop_duplicates()), "rows with astype(str)")
print(len(pay["salary"].map(lambda v: json.dumps(v, sort_keys=True)).drop_duplicates()), "row with json.dumps(sort_keys=True)")
