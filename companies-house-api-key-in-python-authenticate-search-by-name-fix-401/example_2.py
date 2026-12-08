# Companies House API Key in Python: Authenticate, Search by Name, Fix 401 Errors
# Full write-up: https://dev.to/justaduck_246c07523b5cd0d/companies-house-api-key-in-python-authenticate-search-by-name-fix-401-errors-21ga

import base64
import csv
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

API = "https://api.company-information.service.gov.uk"
PAUSE = 0.6  # 600 requests per 5 minutes = 1 every 0.5 s; stay a little under


class CompaniesHouseError(Exception):
    pass


def get(path, key, params=None):
    url = API + path
    if params:
        url += "?" + urllib.parse.urlencode(params)
    # The key is the Basic auth *username*; the password is empty.
    token = base64.b64encode((key + ":").encode()).decode()
    req = urllib.request.Request(url, headers={"Authorization": "Basic " + token})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                time.sleep(PAUSE)
                return json.load(resp)
        except urllib.error.HTTPError as e:
            if e.code == 401:
                raise CompaniesHouseError("401: key rejected (wrong key, or a key that is not a REST key)")
            if e.code == 404:
                return None  # no company with that number
            if e.code == 429 and attempt < 2:
                reset = int(e.headers.get("X-Ratelimit-Reset", "0"))  # Unix time the window resets
                time.sleep(max(1, reset - int(time.time())))
                continue
            raise CompaniesHouseError(f"HTTP {e.code} for {path}")
    raise CompaniesHouseError("gave up after 3 tries")


def normalize_number(n):
    """Companies House numbers are 8 characters: pad all-digit numbers with zeros."""
    n = n.strip().upper()
    return n.zfill(8) if n.isdigit() else n


def search_by_name(name, key, limit=5):
    data = get("/search/companies", key, {"q": name, "items_per_page": limit})
    return [(i["company_number"], i["title"], i.get("company_status", ""),
             i.get("date_of_creation", "")) for i in data.get("items", [])]


def company_row(number, key):
    c = get("/company/" + normalize_number(number), key)
    if c is None:
        return {"company_number": normalize_number(number), "company_name": "NOT FOUND"}
    addr = c.get("registered_office_address", {})
    return {
        "company_number": c["company_number"],
        "company_name": c["company_name"],
        "status": c.get("company_status", ""),
        "type": c.get("type", ""),
        "incorporated": c.get("date_of_creation", ""),
        "postcode": addr.get("postal_code", ""),
        "sic_codes": " ".join(c.get("sic_codes", [])),
        "accounts_next_due": c.get("accounts", {}).get("next_due", ""),
    }


if __name__ == "__main__":
    key = os.environ.get("COMPANIES_HOUSE_API_KEY")
    if not key:
        sys.exit("Set COMPANIES_HOUSE_API_KEY first")

    print("Search 'marks and spencer group':")
    for row in search_by_name("marks and spencer group", key, limit=3):
        print("  " + " | ".join(row))

    print()
    numbers = ["445790", "00102498", "SC083026", "99999999"]
    rows = [company_row(n, key) for n in numbers]
    fields = ["company_number", "company_name", "status", "type", "incorporated",
              "postcode", "sic_codes", "accounts_next_due"]
    writer = csv.DictWriter(sys.stdout, fieldnames=fields, restval="")
    writer.writeheader()
    writer.writerows(rows)
