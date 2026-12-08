# Pandas drop_duplicates Not Working on Scraped JSON? Lists, IDs and URLs
# Full write-up: https://dev.to/justaduck_246c07523b5cd0d/pandas-dropduplicates-not-working-on-scraped-json-lists-ids-and-urls-pi4

from pathlib import Path

SEEN = Path("seen_urls.txt")

def only_new(df, key="url"):
    seen = set(SEEN.read_text().split()) if SEEN.exists() else set()
    fresh = df[~df[key].isin(seen)].drop_duplicates(subset=key)
    SEEN.write_text("\n".join(sorted(seen | set(fresh[key]))) + "\n")
    return fresh

week1 = pd.DataFrame(dataset_items("knjG69HLEYFoQcTTT"))
week2 = pd.DataFrame(dataset_items("XYhmJmrqYKJ1f4HSD"))
print("run 1 new:", list(only_new(week1)["url"].str[-3:]))
print("run 2 new:", list(only_new(week2)["url"].str[-3:]))
print("run 2 again:", list(only_new(week2)["url"].str[-3:]))
