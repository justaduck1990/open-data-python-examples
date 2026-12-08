# Get Coordinates from Wikipedia Articles in Python (Batch, Nearby, Wikidata Fallback)
# Full write-up: https://dev.to/justaduck_246c07523b5cd0d/get-coordinates-from-wikipedia-articles-in-python-batch-nearby-wikidata-fallback-10ei

from wiki_coords import get_json


def nearby(lat, lon, radius_m=1000, limit=10, lang="en"):
    data = get_json(f"https://{lang}.wikipedia.org/w/api.php", {
        "action": "query", "format": "json", "formatversion": 2,
        "list": "geosearch", "gscoord": f"{lat}|{lon}",
        "gsradius": radius_m, "gslimit": limit, "maxlag": 5,
    })
    return data["query"]["geosearch"]


for p in nearby(48.85822222, 2.2945, radius_m=500, limit=5):
    print(f'{p["dist"]:>6} m  {p["lat"]:.5f}, {p["lon"]:.5f}  {p["title"]}')
