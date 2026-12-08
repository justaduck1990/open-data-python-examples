# SEC EDGAR API in Python: Get Form 4 and 13F Filings by Ticker
# Full write-up: https://dev.to/justaduck_246c07523b5cd0d/sec-edgar-api-in-python-get-form-4-and-13f-filings-by-ticker-39cg

import time
import requests

HEADERS = {
    # The SEC asks for a name and a contact email. Use your own.
    "User-Agent": "ExampleResearch admin@example.com",
    "Accept-Encoding": "gzip, deflate",
}

def ticker_to_cik(ticker):
    r = requests.get("https://www.sec.gov/files/company_tickers.json", headers=HEADERS, timeout=30)
    r.raise_for_status()
    for row in r.json().values():
        if row["ticker"].upper() == ticker.upper():
            return str(row["cik_str"]).zfill(10)
    raise ValueError(f"{ticker} is not in company_tickers.json")

def get_filings(cik, forms=None, since=None):
    url = f"https://data.sec.gov/submissions/CIK{cik}.json"
    r = requests.get(url, headers=HEADERS, timeout=30)
    r.raise_for_status()
    data = r.json()
    recent = data["filings"]["recent"]
    rows = []
    for i, form in enumerate(recent["form"]):
        if forms and form not in forms:
            continue
        if since and recent["filingDate"][i] < since:
            continue
        acc = recent["accessionNumber"][i]
        folder = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{acc.replace('-', '')}"
        rows.append({
            "form": form,
            "filingDate": recent["filingDate"][i],
            "reportDate": recent["reportDate"][i],
            "accessionNumber": acc,
            "primaryDocumentUrl": f"{folder}/{recent['primaryDocument'][i]}",
            "indexUrl": f"{folder}/{acc}-index.htm",
        })
    return data["name"], rows, data["filings"]["files"]

if __name__ == "__main__":
    cik = ticker_to_cik("TSLA")
    time.sleep(0.2)  # stay far below 10 requests per second
    name, rows, older = get_filings(cik, forms={"4"}, since="2026-09-01")
    print(name, cik, len(rows), "Form 4 filings")
    for row in rows[:3]:
        print(row)
    print("older history files:", [f["name"] for f in older])
