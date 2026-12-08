# Bulk SPF and DMARC Check for a List of Domains in Python
# Full write-up: https://dev.to/justaduck_246c07523b5cd0d/bulk-spf-and-dmarc-check-for-a-list-of-domains-in-python-18j6

import csv
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

DOH = "https://cloudflare-dns.com/dns-query"
WORKERS = 1   # raise it for big lists; 1 keeps you at about one request per second
PAUSE = 1.0   # seconds to wait after each request
LOOKUP_TERMS = ("include:", "a:", "a/", "mx:", "mx/", "ptr:", "exists:", "redirect=")


def txt_records(name):
    """Return (status, [joined TXT strings]) for one name."""
    url = DOH + "?" + urllib.parse.urlencode({"name": name, "type": "TXT"})
    req = urllib.request.Request(url, headers={"accept": "application/dns-json"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = json.load(resp)
            time.sleep(PAUSE)
            break
        except Exception:
            if attempt == 2:
                return "ERROR", []
            time.sleep(2 ** attempt)
    status = {0: "NOERROR", 2: "SERVFAIL", 3: "NXDOMAIN"}.get(data["Status"], str(data["Status"]))
    values = []
    for ans in data.get("Answer", []):
        if ans["type"] != 16:  # skip CNAME hops
            continue
        # A long TXT record comes back as several quoted strings: "v=spf1 ..." "...-all"
        # Join them with nothing in between (RFC 7208 section 3.3).
        parts = re.findall(r'"((?:[^"\\]|\\.)*)"', ans["data"])
        values.append("".join(parts))
    return status, values


def is_lookup_term(term):
    t = term.lstrip("+-~?").lower()
    return t in ("a", "mx", "ptr") or t.startswith(LOOKUP_TERMS)


def check(domain):
    status, txt = txt_records(domain)
    spf = [v for v in txt if v.lower().startswith("v=spf1")]
    d_status, d_txt = txt_records("_dmarc." + domain)
    dmarc = [v for v in d_txt if v.startswith("v=DMARC1")]

    row = {"domain": domain, "status": status, "spf_count": len(spf),
           "spf_all": "", "spf_lookups": "", "dmarc_count": len(dmarc),
           "dmarc_p": "", "dmarc_sp": "", "dmarc_rua": ""}
    if len(spf) == 1:
        terms = spf[0].split()[1:]
        row["spf_all"] = next((t for t in terms if t.lstrip("+-~?").lower() == "all"), "")
        row["spf_lookups"] = sum(is_lookup_term(t) for t in terms)
    if len(dmarc) == 1:
        tags = dict(
            kv.strip().split("=", 1) for kv in dmarc[0].split(";") if "=" in kv
        )
        row["dmarc_p"] = tags.get("p", "")
        row["dmarc_sp"] = tags.get("sp", "")
        row["dmarc_rua"] = tags.get("rua", "")
    return row


if __name__ == "__main__":
    domains = [d.strip().lower() for d in open(sys.argv[1]) if d.strip()]
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        rows = list(pool.map(check, domains))
    writer = csv.DictWriter(sys.stdout, fieldnames=rows[0].keys())
    writer.writeheader()
    writer.writerows(rows)
