# Check If a List of Domains Is Still Active in Python (NXDOMAIN, NODATA, SERVFAIL)
# Full write-up: https://dev.to/justaduck_246c07523b5cd0d/check-if-a-list-of-domains-is-still-active-in-python-nxdomain-nodata-servfail-36pb

import csv
import ipaddress
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

DOH = "https://cloudflare-dns.com/dns-query"
UA = "domain-check-example/1.0 (contact: you@example.com)"
PAUSE = 1.0  # seconds between requests; keep it polite
RCODES = {0: "NOERROR", 2: "SERVFAIL", 3: "NXDOMAIN", 5: "REFUSED"}


def get_json(url, headers):
    req = urllib.request.Request(url, headers={"user-agent": UA, **headers})
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, json.load(resp)
    except urllib.error.HTTPError as e:
        return e.code, None
    finally:
        time.sleep(PAUSE)


def dns(name, rtype):
    """Return (status, [answers of that type]) from Cloudflare DoH JSON."""
    url = DOH + "?" + urllib.parse.urlencode({"name": name, "type": rtype})
    code, data = get_json(url, {"accept": "application/dns-json"})
    if data is None:
        return "DoH HTTP %s" % code, []
    status = RCODES.get(data["Status"], str(data["Status"]))
    want = {"A": 1, "NS": 2, "AAAA": 28}[rtype]
    answers = [a["data"] for a in data.get("Answer", []) if a["type"] == want]
    if status == "NOERROR" and not answers:
        status = "NODATA"  # the name exists, but has no record of this type
    return status, answers


def rdap(domain):
    """Ask rdap.org (it redirects to the registry's RDAP server)."""
    code, data = get_json("https://rdap.org/domain/" + domain,
                          {"accept": "application/rdap+json"})
    if code == 404:
        return "not found in RDAP"
    if code != 200 or data is None:
        return "RDAP HTTP %s" % code
    return "registered: " + ", ".join(data.get("status", []))


def http(domain):
    req = urllib.request.Request("https://" + domain + "/", headers={"user-agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return str(resp.status)
    except urllib.error.HTTPError as e:
        return str(e.code)  # the server answered, just not with 2xx
    except urllib.error.URLError as e:
        return type(e.reason).__name__  # TLS error, refused, DNS, ...
    except Exception as e:  # timeouts and other socket errors
        return type(e).__name__
    finally:
        time.sleep(PAUSE)


def check(domain):
    row = {"domain": domain, "a": "", "aaaa": "", "ns": "", "verdict": "", "extra": ""}
    a_status, a = dns(domain, "A")
    row["a"] = a_status
    if a_status in ("NXDOMAIN", "SERVFAIL"):
        row["verdict"] = "does not resolve" if a_status == "NXDOMAIN" else "DNS broken"
        row["extra"] = rdap(domain)  # registered or not? DNS cannot tell you
        return row
    aaaa_status, aaaa = dns(domain, "AAAA")
    ns_status, _ = dns(domain, "NS")
    row["aaaa"], row["ns"] = aaaa_status, ns_status
    ips = a + aaaa
    if not ips:
        row["verdict"] = "exists, no address"
    elif all(not ipaddress.ip_address(ip).is_global for ip in ips):
        row["verdict"] = "resolves to non-public IP"
        row["extra"] = ips[0]
    else:
        row["verdict"] = "resolves"
        row["extra"] = "https " + http(domain)
    return row


if __name__ == "__main__":
    domains = [d.strip().lower() for d in open(sys.argv[1]) if d.strip()]
    rows = [check(d) for d in domains]
    out = csv.DictWriter(sys.stdout, fieldnames=rows[0].keys())
    out.writeheader()
    out.writerows(rows)
