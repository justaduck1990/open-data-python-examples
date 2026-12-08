# Find the Email Provider of a Domain from Its MX Records (Python, Bulk)

Originally published on DEV: https://dev.to/justaduck_246c07523b5cd0d/find-the-email-provider-of-a-domain-from-its-mx-records-python-bulk-2518

> Disclosure: I built the Apify Actor mentioned near the end of this post.

**To find the email provider of a domain, look up its MX records and read the host names: `aspmx.l.google.com` or `smtp.google.com` means Google Workspace, `<something>.mail.protection.outlook.com` means Microsoft 365, `mx.zoho.com` means Zoho Mail, and `*.pphosted.com` or `*.mimecast.com` means a security gateway (Proofpoint, Mimecast) sits in front of the real mailbox.** Only the MX hosts with the lowest preference number count. MX records are public DNS data, so you can check a whole list of domains with Python's standard library and a free DNS-over-HTTPS endpoint, with no API key.

This post builds that script, shows a real run on 15 domains, and covers the cases that give wrong answers in bulk: unsorted answers, `www.` names that hit a CNAME, gateways, null MX and domains with no MX at all. At the end there is a hosted option.

## How do MX records tell you who hosts a domain's email?

An MX record says which server accepts mail for a domain, with a preference number. Senders try the lowest number first (RFC 5321 §5.1). Mail providers tell their customers exactly which host names to put there, so the host name is a reliable fingerprint:

| MX host name ends with | Provider | What it really is |
|---|---|---|
| `google.com`, `googlemail.com` (e.g. `aspmx.l.google.com`) | Google Workspace | Mailbox |
| `gmail-smtp-in.l.google.com` | Gmail (only gmail.com itself) | Mailbox |
| `mail.protection.outlook.com` | Microsoft 365 | Mailbox |
| `zoho.com`, `zoho.eu`, ... | Zoho Mail | Mailbox |
| `messagingengine.com` | Fastmail | Mailbox |
| `protonmail.ch` | Proton Mail | Mailbox |
| `pphosted.com` | Proofpoint | Security gateway |
| `mimecast.com` | Mimecast | Security gateway |
| `messagelabs.com` | Symantec Email Security.cloud | Security gateway |
| `cf-emailsecurity.net` | Cloudflare Email Security | Security gateway |

The Microsoft 365 value comes from its setup doc and the Google one from its current setup guide, which lists `smtp.google.com` (older setups still use `aspmx.l.google.com`) ([Google](https://knowledge.workspace.google.com/admin/domains/set-up-mx-records-for-google-workspace), [Microsoft](https://learn.microsoft.com/en-us/microsoft-365/enterprise/external-domain-name-system-records)). Anything not in your table should stay "unknown". Guessing from a host name like `mail.example.com` is how lead lists end up wrong.

## How do I look up MX records in Python without a library?

`dnspython` is the usual choice (it is what most answers to the [Stack Overflow question on MX lookups in Python](https://stackoverflow.com/questions/559436) use). If you would rather install nothing, Cloudflare's [DNS over HTTPS JSON API](https://developers.cloudflare.com/1.1.1.1/encryption/dns-over-https/make-api-requests/dns-json/) answers a plain GET with `name`, `type` and the header `Accept: application/dns-json`. No key, no sign-up. Cloudflare does not publish a rate limit for it, so I paused one second after every request.

```bash
curl -s -H 'accept: application/dns-json' \
  'https://cloudflare-dns.com/dns-query?name=mozilla.org&type=MX'
```

What came back on 2026-12-01 (Authority section removed):

```json
{"Status":0,"TC":false,"RD":true,"RA":true,"AD":false,"CD":false,
 "Question":[{"name":"mozilla.org","type":15}],
 "Answer":[{"name":"mozilla.org","type":15,"TTL":60,"data":"1 aspmx.l.google.com."},
           {"name":"mozilla.org","type":15,"TTL":60,"data":"5 alt2.aspmx.l.google.com."},
           {"name":"mozilla.org","type":15,"TTL":60,"data":"5 alt1.aspmx.l.google.com."},
           {"name":"mozilla.org","type":15,"TTL":60,"data":"10 aspmx3.googlemail.com."}]}
```

Each `data` string is `<preference> <host>.` with a trailing dot. Type 15 is MX. Note the order: 1, 5, 5, 10 here, but an earlier request a minute before came back in a different order. DNS does not promise any order, so sort by the number yourself.

## The script: one CSV row per domain

Standard library only, tested with Python 3.9. One domain or URL per line in `domains.txt`:

```python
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
```

My `domains.txt` (one entry is a URL on purpose):

```plaintext
mozilla.org
https://www.github.com/about
microsoft.com
zoho.com
fastmail.com
proton.me
dropbox.com
bbc.co.uk
cloudflare.com
wikipedia.org
python.org
example.com
gstatic.com
githubusercontent.com
this-domain-should-not-exist-7q2x.com
```

```bash
python3 mx_provider.py domains.txt > providers.csv
```

Output from two runs on 2026-12-01 (identical both times, about 18 seconds each, 16 requests):

```csvs
domain,status,top_mx,provider,kind,note
mozilla.org,NOERROR,aspmx.l.google.com,Google Workspace,mailbox,
github.com,NOERROR,github-com.mail.protection.outlook.com,Microsoft 365,mailbox,
microsoft.com,NOERROR,microsoft-com.mail.protection.outlook.com,Microsoft 365,mailbox,
zoho.com,NOERROR,smtpin.zoho.com,Zoho Mail,mailbox,
fastmail.com,NOERROR,in1-smtp.messagingengine.com,Fastmail,mailbox,
proton.me,NOERROR,mail.protonmail.ch,Proton Mail,mailbox,
dropbox.com,NOERROR,mxa-001ed902.gslb.pphosted.com mxb-001ed902.gslb.pphosted.com,Proofpoint,gateway,
bbc.co.uk,NOERROR,cluster1.eu.messagelabs.com,Symantec Email Security.cloud,gateway,
cloudflare.com,NOERROR,mxa-canary.global.inbound.cf-emailsecurity.net mxb-canary.global.inbound.cf-emailsecurity.net,Cloudflare Email Security,gateway,
wikipedia.org,NOERROR,mx-in1001.wikimedia.org mx-in2001.wikimedia.org,,,not in table (self-hosted or other provider)
python.org,NOERROR,mail.python.org,,,not in table (self-hosted or other provider)
example.com,NOERROR,,,,null MX (RFC 7505): accepts no mail
gstatic.com,NOERROR,,,,no MX; implicit MX via A record
githubusercontent.com,NOERROR,,,,no MX and no A record
this-domain-should-not-exist-7q2x.com,NXDOMAIN,,,,domain does not exist
```

One branch did not come up in this run: "top MX hosts point to different services". It is in the code, but I did not have a test domain for it. I also did not hit a SERVFAIL, a timeout or a rate limit, so the retry path is untested.

## What gives wrong answers when you check MX records in bulk?

**1. Taking the first record instead of the lowest number.** Answers are not sorted (see the mozilla.org JSON above). Use `min()` on the preference, then keep every host with that number: dropbox.com and cloudflare.com both have two hosts at the top. Backup MX hosts with a higher number are rarely used, so leave them out of the decision.

**2. Looking up `www.` names.** People paste URLs, and URLs start with `www.`. On 2026-12-01, `www.mozilla.org` returned only a CNAME to a CDN, with no MX at all:

```json
{"Status":0,"Question":[{"name":"www.mozilla.org","type":15}],
 "Answer":[{"name":"www.mozilla.org","type":5,"TTL":60,"data":"www-mozilla.fastly-edge.com."}]}
```

Without stripping `www.` the script would say mozilla.org has no mail, while the real domain is on Google Workspace. `www.github.com` happened to work, because its CNAME points to `github.com` and the resolver followed it, but you get a CNAME (type 5) in the answer first, so filter on type 15. The `clean()` function only removes a leading `www.`. It does not reduce `mail.shop.example.co.uk` to the registrable domain; that needs the Public Suffix List (for example the `tldextract` package).

**3. Treating a gateway as the mailbox provider.** dropbox.com, bbc.co.uk and cloudflare.com route inbound mail through Proofpoint, Symantec and Cloudflare Email Security. The MX shows the gateway. The mailbox behind it (Google, Microsoft or anything else) is not visible in the MX record, so label it as a gateway instead of pretending you know. The domain's SPF record sometimes hints at the mailbox provider (an `include:` for Google or Microsoft), but that only proves who may send, not who stores the mail; I covered SPF in a separate post in this series on [bulk SPF and DMARC checks](https://dev.to/justaduck_246c07523b5cd0d/bulk-spf-and-dmarc-check-for-a-list-of-domains-in-python-18j6).

**4. Null MX.** example.com publishes `0 .` (RFC 7505), which means "this domain accepts no mail". Do not report it as an unknown provider.

**5. No MX at all.** A domain with no MX can still receive mail: RFC 5321 §5.1 says senders then use the domain's own address record (the "implicit MX"). gstatic.com had no MX but had an A record. The script checks only A; a domain with only AAAA would also count, so add a second query if you care about that case.

**6. Self-hosted or uncommon providers.** wikipedia.org and python.org run their own mail servers. Leave them blank. A blank is honest; a guess is not.

## How do I make it faster for thousands of domains?

One request per domain (two with no MX) plus a one-second pause means about 17 minutes per 1,000 domains. Run `check()` in a `ThreadPoolExecutor` with a few workers, keep the backoff, and watch for `lookup failed` rows. If you would rather query your own resolver, `dnspython`'s `dns.resolver.resolve(domain, "MX")` returns the same preference and host pairs, and every trap above still applies.

## Is there a hosted option?

There is a hosted version of this on Apify: [bulk-dns-lookup](https://apify.com/justaduck/bulk-dns-lookup) · [bulk-tech-stack-lookup](https://apify.com/justaduck/bulk-tech-stack-lookup). It runs on a schedule, needs no code, and exports CSV, JSON or Excel. See its Store page for the current price.

## FAQ

### How can I tell if a domain uses Google Workspace or Microsoft 365?

Look up the domain's MX records. Google Workspace hosts end in `google.com` or `googlemail.com` (for example `aspmx.l.google.com` or `smtp.google.com`); Microsoft 365 hosts end in `mail.protection.outlook.com`, usually as `<domain-with-dashes>.mail.protection.outlook.com`. Use the hosts with the lowest preference number.

### Why does the MX record show Proofpoint or Mimecast instead of the real provider?

Because the domain sends all inbound mail through that filtering service first, and only the gateway's address is published in DNS. The mailbox provider behind it cannot be read from the MX record. Report the gateway as a gateway rather than a mailbox provider.

### What does an MX record of "0 ." mean?

It is a null MX (RFC 7505): the domain states that it accepts no email at all. example.com publishes one. Treat it as "no mail", not as an unknown provider.

### Can a domain receive email without an MX record?

Yes. If there is no MX, RFC 5321 §5.1 tells senders to deliver to the domain's own address record (A or AAAA), called the implicit MX. In practice most real mail domains publish an MX, so a missing MX on a company domain is worth a second look.

### Do I need an API key to look up MX records in bulk?

No. MX records are public DNS data. Any resolver returns them, and Cloudflare's DNS-over-HTTPS JSON endpoint needs only a GET request with `name`, `type=MX` and the `Accept: application/dns-json` header. Keep the request rate modest, because no limit is published.

Which case trips up your lists most often: gateways hiding the real provider, or domains pasted as URLs?

Disclosure: I built the Apify Actor mentioned in this post.
