# Find the Email Provider of a Domain from Its MX Records (Python, Bulk)
# Full write-up: https://dev.to/justaduck_246c07523b5cd0d/find-the-email-provider-of-a-domain-from-its-mx-records-python-bulk-2518

import csv
import json
import sys
import time
import urllib.parse
import urllib.request

DOH = "https://cloudflare-dns.com/dns-query"
PAUSE = 1.0  # seconds to wait after each request

# MX host-name ending -> (provider, kind). First match wins, so put the
# more specific endings first. "gateway" = a filtering service in front of
# the real mailbox, which DNS cannot see.
PROVIDERS = [
    ("gmail-smtp-in.l.google.com", "Gmail", "mailbox"),
    ("google.com", "Google Workspace", "mailbox"),
    ("googlemail.com", "Google Workspace", "mailbox"),
    ("olc.protection.outlook.com", "Outlook.com", "mailbox"),
    ("mail.protection.outlook.com", "Microsoft 365", "mailbox"),
    ("zoho.com", "Zoho Mail", "mailbox"),
    ("zoho.eu", "Zoho Mail", "mailbox"),
    ("messagingengine.com", "Fastmail", "mailbox"),
    ("protonmail.ch", "Proton Mail", "mailbox"),
    ("pphosted.com", "Proofpoint", "gateway"),
    ("mimecast.com", "Mimecast", "gateway"),
    ("messagelabs.com", "Symantec Email Security.cloud", "gateway"),
    ("cf-emailsecurity.net", "Cloudflare Email Security", "gateway"),
    ("barracudanetworks.com", "Barracuda", "gateway"),
]


def doh(name, rtype):
    """Return (status, [(type, data), ...]) for one DNS question."""
    url = DOH + "?" + urllib.parse.urlencode({"name": name, "type": rtype})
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
    return status, [(a["type"], a["data"]) for a in data.get("Answer", [])]


def clean(entry):
    """'https://www.Example.com/about' -> 'example.com'"""
    host = entry.strip().lower()
    if "://" in host:
        host = urllib.parse.urlsplit(host).hostname or ""
    host = host.split("/")[0].rstrip(".")
    return host[4:] if host.startswith("www.") else host


def provider_of(host):
    for suffix, name, kind in PROVIDERS:
        if host == suffix or host.endswith("." + suffix):
            return name, kind
    return "", ""


def check(entry):
    domain = clean(entry)
    row = {"domain": domain, "status": "", "top_mx": "", "provider": "", "kind": "", "note": ""}
    status, answers = doh(domain, "MX")
    row["status"] = status
    # Keep only MX answers (type 15); a CNAME hop can come first.
    mx = []
    for rtype, data in answers:
        if rtype == 15:
            pref, host = data.split(None, 1)
            mx.append((int(pref), host.rstrip(".").lower()))
    if status != "NOERROR":
        row["note"] = "domain does not exist" if status == "NXDOMAIN" else "lookup failed"
        return row
    if not mx:
        # RFC 5321 section 5.1: no MX -> senders try the domain's own address.
        _, a = doh(domain, "A")
        has_a = any(t == 1 for t, _ in a)
        row["note"] = "no MX; implicit MX via A record" if has_a else "no MX and no A record"
        return row
    if mx == [(0, "")]:
        row["note"] = "null MX (RFC 7505): accepts no mail"
        return row
    best = min(p for p, _ in mx)
    top = sorted(h for p, h in mx if p == best)
    row["top_mx"] = " ".join(top)
    found = {provider_of(h) for h in top}
    if len(found) == 1 and found != {("", "")}:
        row["provider"], row["kind"] = found.pop()
    elif len(found) > 1:
        row["note"] = "top MX hosts point to different services"
    else:
        row["note"] = "not in table (self-hosted or other provider)"
    return row


if __name__ == "__main__":
    entries = [line for line in open(sys.argv[1]) if line.strip()]
    rows = [check(e) for e in entries]
    writer = csv.DictWriter(sys.stdout, fieldnames=rows[0].keys())
    writer.writeheader()
    writer.writerows(rows)
