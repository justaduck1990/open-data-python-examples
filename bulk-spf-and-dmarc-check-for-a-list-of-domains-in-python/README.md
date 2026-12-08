# Bulk SPF and DMARC Check for a List of Domains in Python

Originally published on DEV: https://dev.to/justaduck_246c07523b5cd0d/bulk-spf-and-dmarc-check-for-a-list-of-domains-in-python-18j6

> Disclosure: I built the Apify Actor mentioned near the end of this post.

**To check SPF and DMARC for many domains, you need two TXT lookups per domain: the domain itself (the record starting with `v=spf1`) and `_dmarc.<domain>` (the record starting with `v=DMARC1`).** You can do both with Python's standard library and Cloudflare's free DNS-over-HTTPS JSON endpoint, with no API key and nothing to install. The parts that go wrong in bulk are not the lookups but the parsing: split TXT strings, `redirect=` instead of `all`, and domains with zero or two records.

This post shows a small script that reads a list of domains and writes one CSV row per domain, the traps I hit while writing it, and, at the end, a hosted option if you would rather not run it yourself.

## Where do SPF and DMARC records live in DNS?

Both are plain TXT records, so any DNS tool can read them:

| Check | Name to query | Type | Which TXT counts |
|---|---|---|---|
| SPF | `example.com` | TXT | the one starting with `v=spf1` ([RFC 7208](https://www.rfc-editor.org/rfc/rfc7208)) |
| DMARC | `_dmarc.example.com` | TXT | the one starting with `v=DMARC1` ([RFC 7489](https://www.rfc-editor.org/rfc/rfc7489)) |

A domain usually has many other TXT records (site verification tokens and so on), so you have to filter. Both RFCs also say that more than one matching record is an error: two SPF records is a "permerror" (RFC 7208 §4.5), and with more than one DMARC record, DMARC is not applied (RFC 7489 §6.6.3).

## How do I query DNS over HTTPS from Python without a library?

Cloudflare's [DNS over HTTPS JSON API](https://developers.cloudflare.com/1.1.1.1/encryption/dns-over-https/make-api-requests/dns-json/) answers a GET request at `https://cloudflare-dns.com/dns-query` with `name` and `type` parameters. You must send the header `Accept: application/dns-json`. No key, no sign-up.

```bash
curl -s -H 'accept: application/dns-json' \
  'https://cloudflare-dns.com/dns-query?name=_dmarc.github.com&type=TXT'
```

What came back when I ran it on 2026-12-01:

```json
{"Status":0,"TC":false,"RD":true,"RA":true,"AD":false,"CD":false,
 "Question":[{"name":"_dmarc.github.com","type":16}],
 "Answer":[{"name":"_dmarc.github.com","type":16,"TTL":284,
   "data":"\"v=DMARC1; p=quarantine; sp=reject; pct=100; rua=mailto:dmarc@github.com; ruf=mailto:dmarc@github.com; fo=1\""}]}
```

Three things to know from Cloudflare's page:

- `Status` is the DNS response code (0 = NOERROR, 3 = NXDOMAIN; the full list is at IANA).
- TXT `data` comes back as quoted text, which matters below.
- Cloudflare notes the JSON format "does not have a formal RFC" and may change slightly, and recommends the wire format for critical use. For an audit script, JSON is fine.

The page does not publish a rate limit. I kept my test to about one request per second.

## What breaks when you parse SPF and DMARC in bulk?

These came up on real, public domains while I was testing:

**1. Long TXT records are split into several strings.** A single TXT string holds at most 255 bytes (RFC 1035 §3.3), so long SPF records are published in pieces. GitHub's SPF record on 2026-12-01 comes back as two quoted strings, split in the middle of a host name:

```plaintext
"v=spf1 ip4:192.30.252.0/22 ... include:_spf.salesforce.com include:servers." "mcsv.net include:mktomail.com include:sendgrid.net ... ~all"
```

RFC 7208 §3.3 says to join the strings with nothing in between. Join them with a space and you get `servers. mcsv.net`, two broken terms. (This is also a popular [Stack Overflow question](https://stackoverflow.com/questions/29311071) about splitting DMARC and other TXT records.)

**2. Not every SPF record ends in `all`.** `gmail.com` publishes `v=spf1 redirect=_spf.google.com`. If your script only looks for `-all` / `~all`, it reports gmail.com as having "no all", which is not a problem: the policy lives in the redirect target.

**3. Counting DNS lookups.** SPF allows at most 10 DNS-querying terms (`include`, `a`, `mx`, `ptr`, `exists`, `redirect`; RFC 7208 §4.6.4). My first version counted `all` as an `a` term because `"all".startswith("a")` is true. Match `a`, `a:` and `a/` exactly. Also note the script below counts only the terms in the record itself; the real limit counts nested `include`s too, so treat the number as a lower bound.

**4. Zero or two records.** Count the matches before parsing. Zero means "no SPF" or "no DMARC"; two or more is an error by the RFCs above.

## How do I check SPF and DMARC for a list of domains in Python?

Standard library only (tested with Python 3.9). Put one domain per line in `domains.txt`:

```python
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
```

Run it:

```bash
python3 bulk_check.py domains.txt > report.csv
```

Output from my run on 2026-12-01 (7 domains, 14 requests, about 15 seconds with the polite settings above):

```csvs
domain,status,spf_count,spf_all,spf_lookups,dmarc_count,dmarc_p,dmarc_sp,dmarc_rua
github.com,NOERROR,1,~all,8,1,quarantine,reject,mailto:dmarc@github.com
google.com,NOERROR,1,~all,1,1,reject,,mailto:mailauth-reports@google.com
microsoft.com,NOERROR,1,-all,4,1,reject,,mailto:itex-rua@microsoft.com
apple.com,NOERROR,1,~all,2,1,quarantine,reject,mailto:d@rua.agari.com
wikipedia.org,NOERROR,1,~all,1,1,reject,,mailto:dmarc-rua@wikimedia.org
example.com,NOERROR,1,-all,0,1,reject,reject,
gmail.com,NOERROR,1,,1,1,none,quarantine,mailto:mailauth-reports@google.com
```

How to read it: `spf_all` empty on gmail.com is the `redirect=` case from trap 2. `example.com` publishes `v=spf1 -all` (no mail allowed at all), so 0 lookups is right. `dmarc_p` is the policy receivers are asked to apply: `none` (monitor only), `quarantine` or `reject`.

## How do I make it faster for thousands of domains?

With `WORKERS = 1` and a 1-second pause, each domain takes about 2 seconds, so 1,000 domains is roughly half an hour. Raise `WORKERS` to run several domains in parallel, keep the retry with backoff, and watch for `ERROR` rows. Two notes:

- Cloudflare does not publish a limit for this endpoint, so start small and increase.
- `dnspython` is the usual library if you would rather query your own resolver than an HTTPS endpoint ([docs](https://dnspython.readthedocs.io/)); the parsing traps above are the same either way.

## What if I need it scheduled, or I do not want to maintain a script?

There is a hosted version of this on Apify: [bulk-dns-lookup](https://apify.com/justaduck/bulk-dns-lookup). It runs on a schedule, needs no code, and exports CSV, JSON or Excel. See its Store page for the current price.

## FAQ

### Can I check DMARC for multiple domains for free?

Yes. DMARC is a public TXT record at `_dmarc.<domain>`, so any resolver or DNS-over-HTTPS endpoint returns it at no cost. The script above checks a whole list using Cloudflare's free JSON endpoint and Python's standard library; no API key or account is needed.

### Do I need an API key for Cloudflare DNS over HTTPS?

No. Cloudflare's JSON API is a plain GET to `https://cloudflare-dns.com/dns-query` with `name` and `type`, plus the header `Accept: application/dns-json`. The documentation does not mention keys or a published rate limit, so keep requests modest, start with one request per second, and retry with backoff when a request fails.

### Why does my SPF check fail on records that look fine?

Usually because the TXT record is split into several strings and your code joined them with a space, or because the record ends in `redirect=` instead of `all`. Join the strings with nothing in between (RFC 7208 §3.3) and treat `redirect=` as a valid ending.

### Is it a problem if a domain has two SPF or two DMARC records?

Yes. RFC 7208 §4.5 says two or more SPF records cause a permerror, and RFC 7489 §6.6.3 says DMARC is not applied when more than one DMARC record is found. Count the records starting with `v=spf1` or `v=DMARC1` before you parse anything, and report the count.

### Does this check DKIM too?

Not automatically. DKIM keys are TXT records at `<selector>._domainkey.<domain>`, and the selector is not published anywhere central. If you know a domain's selector, query that name for TXT with the same `txt_records()` function and check that the value starts with `v=DKIM1`.

### Does `p=none` mean DMARC is broken?

No. `p=none` is a valid policy that asks receivers to only report, not quarantine or reject. In the run above, gmail.com used `p=none` with `sp=quarantine`. Whether that fits your domain is a policy choice for the domain owner, not a format error in the record.

Which check would you add next: nested `include` counting, or DKIM selectors?

Disclosure: I built the Apify Actor mentioned in this post.
