# SEC EDGAR API in Python: Get Form 4 and 13F Filings by Ticker
# Full write-up: https://dev.to/justaduck_246c07523b5cd0d/sec-edgar-api-in-python-get-form-4-and-13f-filings-by-ticker-39cg

name, rows, _ = get_filings("0001067983", forms={"13F-HR", "13F-HR/A"}, since="2025-01-01")
print(name, len(rows), "13F-HR filings since 2025-01-01")
