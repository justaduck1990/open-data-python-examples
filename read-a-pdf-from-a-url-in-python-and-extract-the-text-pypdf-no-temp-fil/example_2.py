# Read a PDF from a URL in Python and Extract the Text (pypdf, No Temp File)
# Full write-up: https://dev.to/justaduck_246c07523b5cd0d/read-a-pdf-from-a-url-in-python-and-extract-the-text-pypdf-no-temp-file-3gg9

import io
import sys

import requests
from pypdf import PdfReader

HEADERS = {"User-Agent": "ExampleResearch admin@example.com"}  # use your own


def fetch_pdf(url):
    """Download a PDF into memory and make sure it really is a PDF."""
    resp = requests.get(url, headers=HEADERS, timeout=60)
    resp.raise_for_status()
    data = resp.content
    if not data.startswith(b"%PDF-"):
        ctype = resp.headers.get("Content-Type", "?")
        raise ValueError(f"not a PDF (Content-Type {ctype}, starts with {data[:15]!r})")
    return data


def parse_pages(spec, page_count):
    """'1-3,5,10-' -> sorted 1-based page numbers that exist in the file."""
    if not spec:
        return list(range(1, page_count + 1))
    wanted = set()
    for part in spec.replace(" ", "").split(","):
        if "-" in part:
            start, end = part.split("-", 1)
            start = int(start or 1)
            end = int(end) if end else page_count
            wanted.update(range(start, end + 1))
        elif part:
            wanted.add(int(part))
    return sorted(p for p in wanted if 1 <= p <= page_count)


def extract(data, pages=None):
    reader = PdfReader(io.BytesIO(data))  # bytes in memory, no temp file
    if reader.is_encrypted:
        # check this first: with a user password even len(reader.pages) raises
        raise ValueError("encrypted PDF, skipped")
    selected = parse_pages(pages, len(reader.pages))
    rows = []
    for n in selected:
        page = reader.pages[n - 1]
        text = page.extract_text() or ""
        rows.append({
            "page": n,
            "chars": len(text.strip()),
            "images": len(page.images),
            "text": text,
        })
    meta = reader.metadata or {}
    return {"pageCount": len(reader.pages), "title": meta.get("/Title"), "pages": rows}


if __name__ == "__main__":
    source = sys.argv[1]
    pages = sys.argv[2] if len(sys.argv) > 2 else None
    if source.startswith("https://"):
        data = fetch_pdf(source)
    else:
        data = open(source, "rb").read()
    doc = extract(data, pages)
    print(f"{source} | {len(data)} bytes | {doc['pageCount']} pages | {doc['title']}")
    for p in doc["pages"]:
        if p["chars"]:
            first = p["text"].strip().splitlines()[0]
            print(f"  page {p['page']}: {p['chars']} chars | {first}")
        elif p["images"]:
            print(f"  page {p['page']}: no text layer, {p['images']} image(s): needs OCR")
        else:
            print(f"  page {p['page']}: empty page")
