# SEC EDGAR API in Python: Get Form 4 and 13F Filings by Ticker
# Full write-up: https://dev.to/justaduck_246c07523b5cd0d/sec-edgar-api-in-python-get-form-4-and-13f-filings-by-ticker-39cg

def older_filings(files):
    for f in files:
        time.sleep(0.2)
        url = f"https://data.sec.gov/submissions/{f['name']}"
        cols = requests.get(url, headers=HEADERS, timeout=30).json()
        for i, form in enumerate(cols["form"]):
            yield form, cols["filingDate"][i], cols["accessionNumber"][i]
