# Bulk Domain to IP Lookup in Python (IPv4 and IPv6, to CSV)
# Full write-up: https://dev.to/justaduck_246c07523b5cd0d/bulk-domain-to-ip-lookup-in-python-ipv4-and-ipv6-to-csv-ib8

import csv
import ipaddress
import socket
import sys
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlsplit

WORKERS = 10

ERRORS = {
    socket.EAI_NONAME: "NOT_FOUND",   # no such name, or no address for it
    socket.EAI_AGAIN: "TEMP_FAIL",    # resolver timeout / SERVFAIL; retry later
}


def to_host(entry):
    """'https://www.Example.com:443/a?b=1' -> 'www.example.com' (punycode for IDNs)."""
    entry = entry.strip()
    if "://" not in entry:
        entry = "//" + entry          # let urlsplit treat it as a host
    host = urlsplit(entry).hostname or ""
    host = host.rstrip(".")
    return host.encode("idna").decode("ascii") if host else ""


def resolve(entry):
    host = to_host(entry)
    row = {"input": entry.strip(), "host": host, "status": "", "canonical": "",
           "ipv4": "", "ipv6": ""}
    if not host or " " in host or "." not in host:
        row["status"] = "INVALID"
        return row
    try:
        infos = socket.getaddrinfo(host, None, proto=socket.IPPROTO_TCP,
                                   flags=socket.AI_CANONNAME)
    except socket.gaierror as e:
        row["status"] = ERRORS.get(e.errno, "ERROR")
        return row
    addrs = {ipaddress.ip_address(i[4][0]) for i in infos}
    v4 = sorted(a for a in addrs if a.version == 4)
    # skip "::ffff:1.2.3.4" (an IPv4 address mapped into IPv6, not a real AAAA)
    v6 = sorted(a for a in addrs if a.version == 6 and not a.ipv4_mapped)
    row.update(status="OK", canonical=infos[0][3].rstrip("."),
               ipv4=" ".join(map(str, v4)), ipv6=" ".join(map(str, v6)))
    return row


if __name__ == "__main__":
    entries = [line for line in open(sys.argv[1]) if line.strip()]
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        rows = list(pool.map(resolve, entries))
    writer = csv.DictWriter(sys.stdout, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
