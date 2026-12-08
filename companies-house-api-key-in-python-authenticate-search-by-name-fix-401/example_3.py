# Companies House API Key in Python: Authenticate, Search by Name, Fix 401 Errors
# Full write-up: https://dev.to/justaduck_246c07523b5cd0d/companies-house-api-key-in-python-authenticate-search-by-name-fix-401-errors-21ga

from ch_lookup import get, CompaniesHouseError
try:
    get("/company/00445790", "not-a-real-key")
except CompaniesHouseError as e:
    print(e)
