# Find the DNS Provider of a List of Domains from Their Nameservers in Python
# Full write-up: https://dev.to/justaduck_246c07523b5cd0d/find-the-dns-provider-of-a-list-of-domains-from-their-nameservers-in-python-4de5

import csv
import json
import re
import sys
import time
import urllib.parse
import urllib.request

DOH = "https://cloudflare-dns.com/dns-query"
PAUSE = 1.0  # seconds to wait after each request

# NS host name pattern -> DNS provider. Extend this list for your own data.
PROVIDERS = [
    (r"\.ns\.cloudflare\.com$", "Cloudflare"),
    (r"\.foundationdns\.(com|net|org)$", "Cloudflare (Foundation DNS)"),
    (r"\.awsdns-\d+\.", "Amazon Route 53"),
    (r"\.nsone\.net$", "NS1"),
    (r"\.azure-dns\.", "Azure DNS"),
    (r"\.googledomains\.com$", "Google Cloud DNS"),
    (r"\.domaincontrol\.com$", "GoDaddy"),
    (r"\.registrar-servers\.com$", "Namecheap"),
    (r"\.akam\.net$", "Akamai"),
]


def doh(name, rtype="NS"):
    url = DOH + "?" + urllib.parse.urlencode({"name": name, "type": rtype})
    req = urllib.request.Request(url, headers={"accept": "application/dns-json"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = json.load(resp)
            time.sleep(PAUSE)
            return data
        except Exception:
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)


def to_hostname(entry):
    """'https://www.Python.org/about/' -> 'www.python.org'"""
    entry = entry.strip()
    if "://" not in entry:
        entry = "//" + entry
    return urllib.parse.urlsplit(entry).hostname.rstrip(".")


def find_zone(name):
    """Walk up from name until NS records are owned by that exact name."""
    labels = name.split(".")
    for i in range(len(labels) - 1):
        candidate = ".".join(labels[i:])
        data = doh(candidate)
        if data["Status"] == 3:
            return candidate, "NXDOMAIN", []
        if data["Status"] != 0:
            return candidate, "RCODE %d" % data["Status"], []
        ns = sorted(
            a["data"].rstrip(".").lower()
            for a in data.get("Answer", [])
            # type 2 = NS. A CNAME'd name returns the TARGET's NS records,
            # so only accept records whose owner is the name we asked about.
            if a["type"] == 2 and a["name"].rstrip(".").lower() == candidate
        )
        if ns:
            return candidate, "NOERROR", ns
    return name, "NO NS FOUND", []


def providers(zone, hosts):
    found = set()
    for host in hosts:
        if host == zone or host.endswith("." + zone):
            found.add("own nameservers")
            continue
        for pattern, provider in PROVIDERS:
            if re.search(pattern, host):
                found.add(provider)
                break
        else:
            found.add("unknown")
    return "; ".join(sorted(found))


if __name__ == "__main__":
    writer = csv.writer(sys.stdout)
    writer.writerow(["input", "zone", "status", "dns_provider", "nameservers"])
    for line in open(sys.argv[1]):
        if not line.strip():
            continue
        zone, status, ns = find_zone(to_hostname(line))
        writer.writerow([line.strip(), zone, status, providers(zone, ns), " ".join(ns)])
