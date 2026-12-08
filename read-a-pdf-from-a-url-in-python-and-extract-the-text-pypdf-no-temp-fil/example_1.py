# Read a PDF from a URL in Python and Extract the Text (pypdf, No Temp File)
# Full write-up: https://dev.to/justaduck_246c07523b5cd0d/read-a-pdf-from-a-url-in-python-and-extract-the-text-pypdf-no-temp-file-3gg9

import io
import requests
from pypdf import PdfReader

resp = requests.get("https://www.irs.gov/pub/irs-pdf/fw9.pdf", timeout=60)
reader = PdfReader(io.BytesIO(resp.content))
print(len(reader.pages), reader.pages[0].extract_text()[:40])
