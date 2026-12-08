# CAA Record Check in Python: Which CAs Can Issue SSL Certificates for a Domain
# Full write-up: https://dev.to/justaduck_246c07523b5cd0d/caa-record-check-in-python-which-cas-can-issue-ssl-certificates-for-a-domain-2ih8

import csv
import json
import re
import sys
import time
import urllib.parse
import urllib.request

DOH = "https://cloudflare-dns.com/dns-query"
PAUSE = 1.0  # seconds to wait after each request
STATUS = {0: "NOERROR", 2: "SERVFAIL", 3: "NXDOMAIN", 5: "REFUSED"}


def caa_query(name):
    """One CAA query. Returns (status, records, cname_target)."""
    url = DOH + "?" + urllib.parse.urlencode({"name": name, "type": "CAA"})
    req = urllib.request.Request(url, headers={"accept": "application/dns-json"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = json.load(resp)
            time.sleep(PAUSE)
            break
        except Exception:
            if attempt == 2:
                return "ERROR", [], None
            time.sleep(2 ** attempt)
    status = STATUS.get(data["Status"], str(data["Status"]))
    records, cname = [], None
    for ans in data.get("Answer", []):
        if ans["type"] == 5 and cname is None:  # the resolver followed an alias
            cname = ans["data"].rstrip(".")
        if ans["type"] != 257:
            continue
        m = re.match(r'^(\d+)\s+(\S+)\s+"?(.*?)"?$', ans["data"])
        if m:
            records.append((int(m.group(1)), m.group(2).lower(), m.group(3)))
    return status, records, cname


def relevant_caa(fqdn):
    """RFC 8659 section 3: climb from the name toward the root until a CAA set is found."""
    name = fqdn.strip().rstrip(".").lower()
    labels = name.split(".")
    first_cname = None
    for i in range(len(labels)):
        candidate = ".".join(labels[i:])
        status, records, cname = caa_query(candidate)
        if i == 0:
            first_cname = cname
        if status not in ("NOERROR", "NXDOMAIN"):
            # SERVFAIL or timeout is NOT "no CAA". A CA may refuse to issue here.
            return {"name": name, "found_at": candidate, "result": "LOOKUP FAILED: " + status,
                    "cname": first_cname or "", "records": []}
        if records:
            return {"name": name, "found_at": candidate, "result": "found",
                    "cname": first_cname or "", "records": records}
    return {"name": name, "found_at": "", "result": "no CAA anywhere",
            "cname": first_cname or "", "records": []}


def summarize(r):
    recs = r["records"]
    issue = [v.split(";")[0].strip() for f, t, v in recs if t == "issue"]
    wild = [v.split(";")[0].strip() for f, t, v in recs if t == "issuewild"]
    iodef = [v for f, t, v in recs if t == "iodef"]
    critical_unknown = [t for f, t, v in recs if f & 128 and t not in ("issue", "issuewild", "iodef")]
    if r["result"].startswith("LOOKUP FAILED"):
        allowed = "unknown (fix DNS first)"
    elif critical_unknown:
        allowed = "none (unknown critical tag: " + ",".join(critical_unknown) + ")"
    elif not issue and not wild:
        allowed = "any CA"
    else:
        allowed = " ".join(sorted(set(x if x else "(none)" for x in issue))) or "any CA"
    # issuewild overrides issue for wildcard certificates; without it, issue applies
    wild_allowed = " ".join(sorted(set(x if x else "(none)" for x in wild))) if wild else "same as issue"
    return {"name": r["name"], "result": r["result"], "found_at": r["found_at"],
            "cname": r["cname"], "issue": allowed, "issuewild": wild_allowed,
            "iodef": " ".join(iodef)}


if __name__ == "__main__":
    names = [line.strip() for line in open(sys.argv[1]) if line.strip()]
    rows = [summarize(relevant_caa(n)) for n in names]
    writer = csv.DictWriter(sys.stdout, fieldnames=rows[0].keys())
    writer.writeheader()
    writer.writerows(rows)
