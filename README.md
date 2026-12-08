# Open data in Python: tested examples for public APIs

Small, standard-library-first Python examples for free public data sources: job board APIs (Greenhouse, Lever, Ashby, Remote OK, Jobicy), UK and EU tenders (Find a Tender, Contracts Finder, TED), SAM.gov, Companies House, SEC EDGAR, US Secretary of State business registries, DNS records, Wikipedia and Wikidata, arXiv and OpenAlex, PDFs from URLs, and more.

Each folder has the full write-up (`README.md`) and the code from it (`example*.py`). Every example was run before it was published, and the write-ups say on which date. Most need no API key.

If you would rather not run and maintain these yourself, each folder links to a hosted version on [Apify](https://apify.com/justaduck) that I built: same data, on a schedule, exported as CSV, JSON or Excel.

Comparing tools? Side-by-side comparisons of the official APIs and the ready-made Actors for each of these sources (price per 1,000 results, fields, coverage, and when to pick a competitor or the free API instead) are at [apify.justaduck.app](https://apify.justaduck.app/).

## Jobs (Greenhouse, Lever, Ashby, remote boards)

| Example | Hosted version |
|---|---|
| [Free Remote Jobs API in Python: Jobicy's New /api/jobs Endpoint and Remote OK](free-remote-jobs-api-in-python-jobicys-new-apijobs-endpoint-and-remote/) | [remote-jobs-remoteok-jobicy](https://apify.com/justaduck/remote-jobs-remoteok-jobicy) |
| [Greenhouse Job Board API (plus Lever and Ashby): Get Every Open Job](greenhouse-job-board-api-plus-lever-and-ashby-get-every-open-job/) | [greenhouse-lever-ashby-jobs](https://apify.com/justaduck/greenhouse-lever-ashby-jobs) |

## Government tenders and contracts (UK, EU, US)

| Example | Hosted version |
|---|---|
| [UK Government Tenders Data in 2026: Find a Tender API, Contracts Finder API, or a Ready-Made Tool?](uk-government-tenders-data-in-2026-find-a-tender-api-contracts-finder/) | [uk-government-tenders](https://apify.com/justaduck/uk-government-tenders) |
| [Find a Tender API Key: Do You Need One? (Python Example)](find-a-tender-api-key-do-you-need-one-python-example/) | [uk-government-tenders](https://apify.com/justaduck/uk-government-tenders) |
| [TED Europa API: Search EU Tenders by CPV Code in Python](ted-europa-api-search-eu-tenders-by-cpv-code-in-python/) | [eu-ted-tenders](https://apify.com/justaduck/eu-ted-tenders) |
| [SAM.gov Opportunities API in Python, Plus a No-Key CSV Option](samgov-opportunities-api-in-python-plus-a-no-key-csv-option/) | [sam-gov-contract-opportunities](https://apify.com/justaduck/sam-gov-contract-opportunities) |

## Company and filings data (Companies House, SEC EDGAR, US state registries)

| Example | Hosted version |
|---|---|
| [Companies House API Key in Python: Authenticate, Search by Name, Fix 401 Errors](companies-house-api-key-in-python-authenticate-search-by-name-fix-401/) | [companies-house-uk-company-data](https://apify.com/justaduck/companies-house-uk-company-data) |
| [SEC EDGAR API in Python: Get Form 4 and 13F Filings by Ticker](sec-edgar-api-in-python-get-form-4-and-13f-filings-by-ticker/) | [sec-edgar-filings](https://apify.com/justaduck/sec-edgar-filings) |
| [How to Get a List of Newly Registered Businesses (Free State APIs)](how-to-get-a-list-of-newly-registered-businesses-free-state-apis/) | [secretary-of-state-business-search](https://apify.com/justaduck/secretary-of-state-business-search) |

## DNS and domains (SPF, DMARC, MX, NS, CAA, A/AAAA)

| Example | Hosted version |
|---|---|
| [CAA Record Check in Python: Which CAs Can Issue SSL Certificates for a Domain](caa-record-check-in-python-which-cas-can-issue-ssl-certificates-for-a/) | [bulk-dns-lookup](https://apify.com/justaduck/bulk-dns-lookup) |
| [Check If a List of Domains Is Still Active in Python (NXDOMAIN, NODATA, SERVFAIL)](check-if-a-list-of-domains-is-still-active-in-python-nxdomain-nodata-s/) | [bulk-dns-lookup](https://apify.com/justaduck/bulk-dns-lookup) |
| [Find the Email Provider of a Domain from Its MX Records (Python, Bulk)](find-the-email-provider-of-a-domain-from-its-mx-records-python-bulk/) | [bulk-dns-lookup](https://apify.com/justaduck/bulk-dns-lookup) · [bulk-tech-stack-lookup](https://apify.com/justaduck/bulk-tech-stack-lookup) |
| [Find the DNS Provider of a List of Domains from Their Nameservers in Python](find-the-dns-provider-of-a-list-of-domains-from-their-nameservers-in-p/) | [bulk-dns-lookup](https://apify.com/justaduck/bulk-dns-lookup) |
| [Bulk Domain to IP Lookup in Python (IPv4 and IPv6, to CSV)](bulk-domain-to-ip-lookup-in-python-ipv4-and-ipv6-to-csv/) | [bulk-dns-lookup](https://apify.com/justaduck/bulk-dns-lookup) |
| [Bulk SPF and DMARC Check for a List of Domains in Python](bulk-spf-and-dmarc-check-for-a-list-of-domains-in-python/) | [bulk-dns-lookup](https://apify.com/justaduck/bulk-dns-lookup) |

## Website tech stack

| Example | Hosted version |
|---|---|
| [Check What CMS a Website Uses in Python: Detect the Tech Stack of a List of Sites](check-what-cms-a-website-uses-in-python-detect-the-tech-stack-of-a-lis/) | [bulk-tech-stack-lookup](https://apify.com/justaduck/bulk-tech-stack-lookup) |

## Wikipedia and Wikidata

| Example | Hosted version |
|---|---|
| [Wikidata SPARQL in Python: City Population and Country Without Duplicate Rows](wikidata-sparql-in-python-city-population-and-country-without-duplicat/) | [wikipedia-wikidata-scraper](https://apify.com/justaduck/wikipedia-wikidata-scraper) |
| [Get Coordinates from Wikipedia Articles in Python (Batch, Nearby, Wikidata Fallback)](get-coordinates-from-wikipedia-articles-in-python-batch-nearby-wikidat/) | [wikipedia-wikidata-scraper](https://apify.com/justaduck/wikipedia-wikidata-scraper) |
| [Wikipedia Search API in Python: list=search, opensearch and generator=search](wikipedia-search-api-in-python-listsearch-opensearch-and-generatorsear/) | [wikipedia-wikidata-scraper](https://apify.com/justaduck/wikipedia-wikidata-scraper) |
| [Wikipedia API: Get a Whole Article as Plain Text in Python (for RAG)](wikipedia-api-get-a-whole-article-as-plain-text-in-python-for-rag/) | [wikipedia-wikidata-scraper](https://apify.com/justaduck/wikipedia-wikidata-scraper) |
| [Wikipedia Pageviews API in Python: Daily Views for a List of Articles](wikipedia-pageviews-api-in-python-daily-views-for-a-list-of-articles/) | [wikipedia-wikidata-scraper](https://apify.com/justaduck/wikipedia-wikidata-scraper) |

## Research papers (arXiv, OpenAlex)

| Example | Hosted version |
|---|---|
| [How to Find the Most Cited Papers on a Topic with Python and the OpenAlex API](how-to-find-the-most-cited-papers-on-a-topic-with-python-and-the-opena/) | [openalex-arxiv-papers](https://apify.com/justaduck/openalex-arxiv-papers) |
| [arXiv API Python Example: Date Ranges, Rate Limits, Citation Counts](arxiv-api-python-example-date-ranges-rate-limits-citation-counts/) | [openalex-arxiv-papers](https://apify.com/justaduck/openalex-arxiv-papers) |

## Files and data cleaning (PDF text, image downloads, de-duplication)

| Example | Hosted version |
|---|---|
| [Pandas drop_duplicates Not Working on Scraped JSON? Lists, IDs and URLs](pandas-dropduplicates-not-working-on-scraped-json-lists-ids-and-urls/) | [dedup-datasets-new-items](https://apify.com/justaduck/dedup-datasets-new-items) |
| [Bulk Download Images from a URL List in Excel with Python (No pandas)](bulk-download-images-from-a-url-list-in-excel-with-python-no-pandas/) | [bulk-image-file-downloader](https://apify.com/justaduck/bulk-image-file-downloader) |
| [Read a PDF from a URL in Python and Extract the Text (pypdf, No Temp File)](read-a-pdf-from-a-url-in-python-and-extract-the-text-pypdf-no-temp-fil/) | [pdf-to-text-extractor](https://apify.com/justaduck/pdf-to-text-extractor) |

## License

Code: MIT. Write-ups: also published on [DEV](https://dev.to/justaduck_246c07523b5cd0d). Data returned by each API is under that source's own terms (for example the Open Government Licence for UK data, CC0 for Wikidata).
