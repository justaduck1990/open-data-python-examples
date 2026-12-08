# Bulk Domain to IP Lookup in Python (IPv4 and IPv6, to CSV)

Originally published on DEV: https://dev.to/justaduck_246c07523b5cd0d/bulk-domain-to-ip-lookup-in-python-ipv4-and-ipv6-to-csv-ib8

> Disclosure: I built the Apify Actor mentioned near the end of this post.

**To turn a list of domains into IP addresses in Python, call `socket.getaddrinfo()` for each host (not `socket.gethostbyname()`, which returns a single IPv4 address), collect the IPv4 and IPv6 results separately, and run the lookups in a thread pool.** Strip URLs down to the host name first, and check that you actually got the AAAA (IPv6) results: on my Mac, the default `getaddrinfo()` call silently left them out.

This post walks through a standard-library script that reads domains or URLs from a file and writes one CSV row per host, the traps I hit while testing it, and, at the end, a hosted option.

## Why does `gethostbyname()` return only one IP?

Because it was designed to. The [Python docs](https://docs.python.org/3/library/socket.html) say `gethostbyname()` "does not support IPv6 name resolution" and point to `getaddrinfo()` for dual-stack lookups. Here are the three calls side by side on `python.org`:

```python
import socket

host = "python.org"
print(socket.gethostbyname(host))
print(socket.gethostbyname_ex(host))
print(sorted({i[4][0] for i in socket.getaddrinfo(host, None, proto=socket.IPPROTO_TCP)}))
```

Output on 2026-12-01 (macOS, Python 3.9.6):

```plaintext
151.101.192.223
('python.org', [], ['151.101.128.223', '151.101.0.223', '151.101.64.223', '151.101.192.223'])
['151.101.0.223', '151.101.128.223', '151.101.192.223', '151.101.64.223']
```

- `gethostbyname()` gave one of the four IPv4 addresses.
- `gethostbyname_ex()` gave all four, but IPv4 only.
- `getaddrinfo()` with default flags *also* gave IPv4 only, even though python.org publishes four AAAA records. That is the next trap.

This is the most-viewed form of the question on Stack Overflow ([How do I get a website's IP address using Python 3.x?](https://stackoverflow.com/questions/4815065), about 14,000 views).

## Why is `getaddrinfo()` missing the IPv6 addresses?

`getaddrinfo()` is a wrapper around the operating system's resolver, and the OS applies its own defaults. What I measured on macOS 14 with Python 3.9.6, for `python.org`:

| Call | IPv4 | IPv6 |
|---|---|---|
| `getaddrinfo(host, None, proto=IPPROTO_TCP)` (flags=0) | 4 | 0 |
| same with `flags=AI_ADDRCONFIG` | 4 | 0 |
| same with `flags=AI_CANONNAME` | 4 | 4 real AAAA addresses |
| `getaddrinfo(host, None, AF_INET6, ...)` | 0 | 4 addresses like `::ffff:151.101.0.223` |

My machine has no global IPv6 address, and with flags=0 macOS behaved like `AI_ADDRCONFIG` ("only return IPv6 if this machine has IPv6"). Asking for `AF_INET6` alone returned IPv4 addresses mapped into IPv6 (`::ffff:…`), which are not AAAA records at all.

The script below uses `AI_CANONNAME` (which also gives you the final name after CNAMEs) and drops `::ffff:` mapped addresses. I only tested this on macOS; Linux (glibc) and Windows have their own defaults, so run the comparison above on your machine before trusting an empty `ipv6` column. If you need the raw DNS answer regardless of your network, query A and AAAA directly with [dnspython](https://www.dnspython.org/) or a DNS-over-HTTPS endpoint.

## How do I resolve a list of domains or URLs to IPs in Python?

Standard library only. Put one domain or URL per line in `domains.txt`:

```plaintext
example.com
https://www.wikipedia.org/wiki/DNS
www.github.com
python.org
münchen.de
cloudflare.com
this-domain-should-not-exist-4821.com
not a domain
```

The script (`domain_to_ip.py`):

```python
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
```

Run it:

```bash
python3 domain_to_ip.py domains.txt > ips.csv
```

Output from my run on 2026-12-03 (identical to my 2026-12-01 runs, except that the rotating `www.github.com` address changed):

```csvs
input,host,status,canonical,ipv4,ipv6
example.com,example.com,OK,example.com,104.20.23.154 172.66.147.243,2606:4700:10::6814:179a 2606:4700:10::ac42:93f3
https://www.wikipedia.org/wiki/DNS,www.wikipedia.org,OK,dyna.wikimedia.org,103.102.166.224,2001:df2:e500:ed1a::1
www.github.com,www.github.com,OK,github.com,20.27.163.208,
python.org,python.org,OK,python.org,151.101.0.223 151.101.64.223 151.101.128.223 151.101.192.223,2a04:4e42::223 2a04:4e42:200::223 2a04:4e42:400::223 2a04:4e42:600::223
münchen.de,xn--mnchen-3ya.de,OK,xn--mnchen-3ya.de,194.246.166.100,2a00:1830:a001:f00a::100
cloudflare.com,cloudflare.com,OK,cloudflare.com,104.16.132.229 104.16.133.229,2606:4700::6810:84e5 2606:4700::6810:85e5
this-domain-should-not-exist-4821.com,this-domain-should-not-exist-4821.com,NOT_FOUND,,,
not a domain,not a domain,INVALID,,,
```

How to read it:

- **URLs work.** The Wikipedia URL was reduced to `www.wikipedia.org`. Its `canonical` column shows the name the CNAME chain ends at, `dyna.wikimedia.org`.
- **Empty `ipv6` can be real.** `www.github.com` has no AAAA record; I checked the same name against Cloudflare's DNS-over-HTTPS API and got only the CNAME to `github.com`, no IPv6.
- **Internationalized names** are converted to punycode (`xn--mnchen-3ya.de`) before the lookup.
- **Failures get one line.** A name that does not resolve is `NOT_FOUND` and the script moves on. `TEMP_FAIL` is for resolver timeouts; I did not hit one in testing, so that branch is untested.

## What should I know before trusting the results?

Things I ran into, or that the tools document:

1. **Location matters.** CDNs and large sites answer differently depending on where the query comes from, and many rotate addresses between queries. My two runs matched, but a run from another network may not. Treat the result as "what this resolver returned at this time".
2. **Your OS can answer before DNS does.** `getaddrinfo()` reads `/etc/hosts` (Windows: `C:\Windows\System32\drivers\etc\hosts`) and the system cache. If someone mapped a domain in that file, you get that address, not the public one.
3. **`canonical` is only the last name.** `getaddrinfo()` returns the end of the CNAME chain, not every hop. For the full chain, query CNAME records directly.
4. **There is no timeout argument.** `getaddrinfo()` waits as long as the OS resolver does. The thread pool keeps one slow domain from blocking the rest, but a list full of dead domains can still take a while.
5. **Order is not stable.** `gethostbyname_ex()` returned the four addresses in a different order than `getaddrinfo()`. Sort them (with `ipaddress`, not as strings; `151.101.128.223` sorts before `151.101.64.223` as text) if you plan to diff runs.

## How fast is it for thousands of domains?

The eight lines above finished in under 0.1 seconds here, but the answers were already in my system's cache by then, and all eight ran in parallel with `WORKERS = 10`. For a large list, the speed depends on your resolver and how many names do not answer. Raise `WORKERS` gradually; a home router or office resolver may not enjoy hundreds of parallel queries. If you need one fixed resolver for every lookup, use dnspython's `Resolver` with explicit nameservers instead of the OS.

## What if I want this hosted, or exported without running a script?

There is a hosted version of this on Apify: [bulk-dns-lookup](https://apify.com/justaduck/bulk-dns-lookup). It runs on a schedule, needs no code, and exports CSV, JSON or Excel. See its Store page for the current price.

## FAQ

### How do I get all IP addresses of a domain in Python, not just one?

Use `socket.getaddrinfo()` and collect every address from the results, or `socket.gethostbyname_ex()` if you only need IPv4. `socket.gethostbyname()` returns a single IPv4 address even when the domain publishes several, and the Python documentation says it does not support IPv6.

### Why does my Python script return no IPv6 addresses for a domain that has them?

`getaddrinfo()` follows your operating system's defaults. On macOS I saw flags=0 behave like `AI_ADDRCONFIG`, which hides IPv6 results when the machine has no IPv6 address. Passing `flags=socket.AI_CANONNAME` returned the real AAAA records there; to get them regardless of your OS and network, query AAAA directly with dnspython or DNS over HTTPS.

### How do I convert a list of URLs to IP addresses?

Reduce each URL to its host name first with `urllib.parse.urlsplit(url).hostname`, then resolve the host. Entries without a scheme, such as `example.com/page`, need a `//` prefix so `urlsplit` reads them as a host rather than a path.

### Why do I get different IPs than a colleague for the same domain?

Large sites and CDNs answer based on where the query comes from and often rotate addresses. Your `/etc/hosts` file and local DNS cache can also override the public answer. Record which machine and time a result came from.

### What does `::ffff:1.2.3.4` mean in my results?

It is an IPv4 address mapped into IPv6 notation, which some systems return when you ask for `AF_INET6` and the domain only has IPv4. It is not an AAAA record. Filter it out with `ipaddress.ip_address(x).ipv4_mapped`.

Have you hit a platform where `getaddrinfo()` behaves differently from what I saw on macOS?

Disclosure: I built the Apify Actor mentioned in this post.
