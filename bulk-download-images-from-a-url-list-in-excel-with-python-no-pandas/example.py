# Bulk Download Images from a URL List in Excel with Python (No pandas)
# Full write-up: https://dev.to/justaduck_246c07523b5cd0d/bulk-download-images-from-a-url-list-in-excel-with-python-no-pandas-4dgj

import csv
import hashlib
import posixpath
import re
import sys
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
      "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
      "pr": "http://schemas.openxmlformats.org/package/2006/relationships"}
USER_AGENT = "xlsx-image-downloader/1.0 (personal script; python urllib)"
PAUSE = 1.0            # seconds between downloads
MAX_BYTES = 20 * 1024 * 1024


def read_first_sheet(path):
    """Return the first worksheet of an .xlsx file as a list of {column letter: text} dicts."""
    with zipfile.ZipFile(path) as z:
        shared = []
        if "xl/sharedStrings.xml" in z.namelist():
            for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall("m:si", NS):
                shared.append("".join(t.text or "" for t in si.iter("{%s}t" % NS["m"])))
        wb = ET.fromstring(z.read("xl/workbook.xml"))
        rid = wb.find("m:sheets/m:sheet", NS).get("{%s}id" % NS["r"])
        rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
        target = next(r.get("Target") for r in rels.findall("pr:Relationship", NS) if r.get("Id") == rid)
        sheet_path = target.lstrip("/") if target.startswith("/") else posixpath.join("xl", target)
        rows = []
        for row in ET.fromstring(z.read(sheet_path)).iter("{%s}row" % NS["m"]):
            values = {}
            for c in row.findall("m:c", NS):
                col = re.match(r"[A-Z]+", c.get("r")).group()
                kind, v = c.get("t"), c.find("m:v", NS)
                if kind == "s":
                    values[col] = shared[int(v.text)]
                elif kind == "inlineStr":
                    values[col] = "".join(t.text or "" for t in c.iter("{%s}t" % NS["m"]))
                elif v is not None:
                    values[col] = v.text or ""
            rows.append(values)
        return rows


def sniff(data):
    """Decide the image type from the first bytes, not from the URL or Content-Type."""
    if data[:3] == b"\xff\xd8\xff":
        return "jpg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return "gif"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    head = data[:1024].lstrip().lower()
    if head.startswith(b"<svg") or (head.startswith(b"<?xml") and b"<svg" in head):
        return "svg"  # an HTML page that merely contains <svg> does not start this way
    return None


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                return resp.status, resp.headers.get_content_type(), resp.read(MAX_BYTES + 1)
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504) and attempt < 2:
                time.sleep(int(e.headers.get("Retry-After", "0") or 0) or 2 ** (attempt + 1))
                continue
            return e.code, e.headers.get_content_type(), b""
        except (urllib.error.URLError, TimeoutError) as e:
            if attempt == 2:
                return None, None, str(e).encode()
            time.sleep(2 ** (attempt + 1))


def main(xlsx, name_col, url_col, out_dir):
    out = Path(out_dir)
    out.mkdir(exist_ok=True)
    rows = read_first_sheet(xlsx)
    header = {v.strip().lower(): k for k, v in rows[0].items()}
    name_key, url_key = header[name_col], header[url_col]
    seen, manifest, saved = {}, [], []
    for n, row in enumerate(rows[1:], start=2):  # spreadsheet row number
        url = row.get(url_key, "").strip()
        name = re.sub(r"[^A-Za-z0-9._-]", "-", row.get(name_key, "").strip()) or f"row{n}"
        rec = {"row": n, "name": name, "url": url, "status": "skipped", "reason": "",
               "file": "", "bytes": "", "sha256": ""}
        if not url.startswith("https://"):
            rec["reason"] = "not an https URL"
        elif url in seen:
            rec["reason"] = f"same URL as row {seen[url]}"
        else:
            seen[url] = n
            status, ctype, data = fetch(url)
            time.sleep(PAUSE)
            kind = sniff(data) if status == 200 else None
            if status != 200:
                rec["reason"] = f"HTTP {status}" if status else "network error"
            elif len(data) > MAX_BYTES:
                rec["reason"] = "larger than MAX_BYTES"
            elif kind is None:
                rec["reason"] = f"not an image ({ctype})"
            else:
                fname = f"{name}.{kind}"
                (out / fname).write_bytes(data)
                saved.append(fname)
                rec.update(status="saved", file=fname, bytes=len(data),
                           sha256=hashlib.sha256(data).hexdigest())
        manifest.append(rec)
    with zipfile.ZipFile(out / "images.zip", "w", zipfile.ZIP_STORED) as z:
        for fname in saved:
            z.write(out / fname, fname)
    with open(out / "manifest.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(manifest[0]))
        w.writeheader()
        w.writerows(manifest)
    print(f"{len(saved)} saved, {len(manifest) - len(saved)} skipped -> {out}/images.zip")


if __name__ == "__main__":
    main(*sys.argv[1:5])
