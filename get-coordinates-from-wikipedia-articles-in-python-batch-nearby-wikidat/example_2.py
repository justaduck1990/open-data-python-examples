# Get Coordinates from Wikipedia Articles in Python (Batch, Nearby, Wikidata Fallback)
# Full write-up: https://dev.to/justaduck_246c07523b5cd0d/get-coordinates-from-wikipedia-articles-in-python-batch-nearby-wikidata-fallback-10ei

from wiki_coords import get_json

titles = ["Eiffel Tower", "Statue of Liberty", "Big Ben", "Colosseum", "Taj Mahal",
          "Sydney Opera House", "Golden Gate Bridge", "Machu Picchu", "Petra",
          "Acropolis of Athens", "Christ the Redeemer (statue)", "Mount Fuji",
          "Burj Khalifa", "Stonehenge", "Angkor Wat"]
data = get_json("https://en.wikipedia.org/w/api.php", {
    "action": "query", "format": "json", "formatversion": 2,
    "prop": "coordinates", "titles": "|".join(titles),   # no colimit
})
with_coords = [p["title"] for p in data["query"]["pages"] if "coordinates" in p]
print(len(with_coords), "of", len(titles), "pages have coordinates")
print("continue:", data.get("continue"))
