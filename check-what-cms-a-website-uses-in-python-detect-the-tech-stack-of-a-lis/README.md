# Check What CMS a Website Uses in Python: Detect the Tech Stack of a List of Sites

Originally published on DEV: https://dev.to/justaduck_246c07523b5cd0d/check-what-cms-a-website-uses-in-python-detect-the-tech-stack-of-a-list-of-sites-37ip

> Disclosure: I built the Apify Actor mentioned near the end of this post.

**To check what CMS a website uses, request its homepage once and look for fingerprints the software itself leaves: a `<meta name="generator">` tag, fixed file paths like `/wp-content/` or `/_next/static/`, and response headers like `powered-by: Shopify` or `x-generator: Drupal`.** With Python `requests` and a short rule list you can do this for a whole list of sites. Read each site's `robots.txt` first, send an honest User-Agent, and ask for HTML explicitly: on 1 December 2026, nextjs.org answered my first script with Markdown instead of HTML, and the script missed Next.js on the Next.js website.

This post builds that script, shows a real run on six public sites, and lists the traps that give wrong answers. At the end there is a hosted option if you would rather not maintain the rules yourself.

## Where does a website give away its CMS or platform?

Most platforms leave the same few kinds of marks in the first HTML response:

| Where | Example | What it tells you |
|---|---|---|
| `<meta name="generator">` | `WordPress 7.3-alpha-65904`, `Drupal 11` | CMS, sometimes the version |
| Response headers | `powered-by: Shopify`, `x-generator: Drupal 11`, `x-powered-by: Next.js` | Platform or framework |
| Fixed asset paths in the HTML | `/wp-content/plugins/`, `/wp-includes/`, `/_next/static/`, `/cdn/shop/` | Platform, even when the generator tag is removed |
| CDN and hosting headers | `cf-ray` (Cloudflare), `x-vercel-id` (Vercel), `server: nginx` | Infrastructure, not the CMS |

None of these is guaranteed. Site owners can remove the generator tag, and Next.js has a documented [`poweredByHeader: false`](https://nextjs.org/docs/app/api-reference/config/next-config-js/poweredByHeader) option that turns off its `x-powered-by` header (nextjs.org itself did not send it in my run). That is why it helps to check several signals per platform and keep the evidence next to each answer.

## The script: robots.txt first, then one homepage request

What it does for each domain:

1. Read `https://<host>/robots.txt` once and parse it with `urllib.robotparser`.
2. If the homepage is allowed, request `https://<host>/` without following redirects automatically. Each redirect hop is checked against robots.txt again (a new host gets its own robots.txt).
3. Match headers, the generator tag and the HTML against a rule list. Each rule has a confidence, and several matches are combined as `1 - (1 - a)(1 - b)`.
4. Write one CSV row per detected technology, with the evidence.

It pauses one second after every request, so it is slow on purpose.

```python
import csv
import re
import sys
import time
from urllib.parse import urljoin, urlsplit
from urllib.robotparser import RobotFileParser

import requests

UA = "ExampleResearch/1.0 (admin@example.com)"
TIMEOUT = 15
PAUSE = 1.0  # seconds between any two requests

session = requests.Session()
session.headers["User-Agent"] = UA
session.headers["Accept"] = "text/html,application/xhtml+xml;q=0.9,*/*;q=0.8"

# (name, category, where, pattern, confidence)
# where: "header:<name>", "meta-generator" or "html"
RULES = [
    ("WordPress", "CMS", "meta-generator", r"^WordPress", 100),
    ("WordPress", "CMS", "html", r"/wp-content/(?:themes|plugins)/", 90),
    ("WordPress", "CMS", "html", r"/wp-includes/", 90),
    ("WordPress", "CMS", "html", r"/wp-content/uploads/", 50),
    ("Drupal", "CMS", "meta-generator", r"^Drupal", 100),
    ("Drupal", "CMS", "header:x-generator", r"^Drupal", 100),
    ("Shopify", "Ecommerce", "header:powered-by", r"^Shopify", 100),
    ("Shopify", "Ecommerce", "header:x-shopify-stage", r"", 100),
    ("Shopify", "Ecommerce", "html", r"//cdn\.shopify\.com/|/cdn/shop/", 100),
    ("WooCommerce", "Ecommerce", "html", r"/wp-content/plugins/woocommerce/", 90),
    ("Next.js", "JS framework", "header:x-powered-by", r"^Next\.js", 100),
    ("Next.js", "JS framework", "html", r"/_next/static/", 100),
    ("Nuxt", "JS framework", "html", r"/_nuxt/", 90),
    ("Google Tag Manager", "Tag manager", "html", r"googletagmanager\.com/gtm\.js", 100),
    ("Cloudflare", "CDN", "header:cf-ray", r"", 100),
    ("Fastly", "CDN", "header:x-fastly-request-id", r"", 100),
    ("Vercel", "Hosting", "header:x-vercel-id", r"", 100),
    ("Nginx", "Web server", "header:server", r"^nginx", 100),
    ("Apache", "Web server", "header:server", r"^Apache", 100),
]


def pause():
    time.sleep(PAUSE)


def load_robots(host):
    """Read https://<host>/robots.txt once. Returns a parser, or a note if we must not crawl."""
    url = f"https://{host}/robots.txt"
    try:
        r = session.get(url, timeout=TIMEOUT)
    except requests.RequestException as e:
        return None, f"robots.txt unreachable ({type(e).__name__})"
    finally:
        pause()
    if r.status_code >= 500 or r.status_code in (401, 403, 429):
        return None, f"robots.txt HTTP {r.status_code}"
    rp = RobotFileParser()
    rp.parse([] if r.status_code >= 400 else r.text.splitlines())  # 404 = no rules
    return rp, "ok"


def fetch_homepage(domain, max_redirects=3):
    """Follow redirects by hand so every hop is checked against robots.txt."""
    url = f"https://{domain}/"
    robots = {}  # host -> (parser or None, note)
    for _ in range(max_redirects + 1):
        parts = urlsplit(url)
        if parts.scheme != "https":
            return None, f"redirect to non-HTTPS {url}"
        if parts.hostname not in robots:
            robots[parts.hostname] = load_robots(parts.hostname)
        rp, note = robots[parts.hostname]
        if rp is None:
            return None, f"skipped: {note}"
        if not rp.can_fetch(UA, url):
            return None, f"skipped: robots.txt disallows {parts.path or '/'}"
        try:
            r = session.get(url, timeout=TIMEOUT, allow_redirects=False)
        except requests.RequestException as e:
            return None, f"failed: {type(e).__name__}"
        finally:
            pause()
        if r.is_redirect:
            url = urljoin(url, r.headers["location"])
            continue
        if r.status_code != 200:
            return None, f"failed: HTTP {r.status_code}"
        return r, "ok"
    return None, "too many redirects"


def meta_generator(html):
    m = re.search(r'<meta[^>]+name=["\']generator["\'][^>]*content=["\']([^"\']+)', html, re.I)
    if not m:
        m = re.search(r'<meta[^>]+content=["\']([^"\']+)["\'][^>]*name=["\']generator["\']', html, re.I)
    return m.group(1) if m else ""


def detect(resp):
    html = resp.text if "html" in resp.headers.get("content-type", "") else ""
    gen = meta_generator(html)
    found = {}  # name -> [category, confidence, evidence list]
    for name, cat, where, pattern, conf in RULES:
        hit = None
        if where.startswith("header:"):
            h = where.split(":", 1)[1]
            value = resp.headers.get(h)
            if value is not None and re.search(pattern, value, re.I):
                hit = f"header {h}: {value}"[:80] if pattern else f"header {h}"
        elif where == "meta-generator":
            if gen and re.search(pattern, gen, re.I):
                hit = f"meta generator: {gen}"
        elif where == "html":
            m = re.search(pattern, html)
            if m:
                hit = f'html "{m.group(0)}"'
        if hit:
            entry = found.setdefault(name, [cat, 0, []])
            # combine signals: 1 - (1-a)(1-b)
            entry[1] = round(100 * (1 - (1 - entry[1] / 100) * (1 - conf / 100)))
            entry[2].append(hit)
    return found


def main(domains, out_path="stack.csv"):
    with open(out_path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["domain", "final_url", "status", "technology", "category", "confidence", "evidence"])
        for d in domains:
            resp, note = fetch_homepage(d)
            if resp is None:
                w.writerow([d, "", note, "", "", "", ""])
                print(f"{d}: {note}")
                continue
            found = detect(resp)
            print(f"{d} -> {resp.url} ({len(found)} found)")
            if not found:
                w.writerow([d, resp.url, "ok", "", "", "", ""])
            for name, (cat, conf, ev) in found.items():
                w.writerow([d, resp.url, "ok", name, cat, conf, " | ".join(ev)])
                print(f"  {name:<20} {cat:<13} {conf:>3}  {ev[0]}")


if __name__ == "__main__":
    main(sys.argv[1:] or [
        "wordpress.org", "nextjs.org", "www.drupal.org",
        "www.allbirds.com", "python.org", "www.facebook.com",
    ])
```

Put your own contact address in `UA` so a site owner can reach you.

## What a real run looks like

I ran it on 2026-12-04 (Python 3.9, requests 2.32). Six sites took about 19 seconds, almost all of it the one-second pauses. Console output, unedited:

```plaintext
wordpress.org -> https://wordpress.org/ (3 found)
  WordPress            CMS           100  meta generator: WordPress 7.3-alpha-65904
  Google Tag Manager   Tag manager   100  html "googletagmanager.com/gtm.js"
  Nginx                Web server    100  header server: nginx
nextjs.org -> https://nextjs.org/ (2 found)
  Next.js              JS framework  100  html "/_next/static/"
  Vercel               Hosting       100  header x-vercel-id
www.drupal.org -> https://new.drupal.org/ (2 found)
  Drupal               CMS           100  meta generator: Drupal 11 (https://www.drupal.org)
  Apache               Web server    100  header server: Apache
www.allbirds.com -> https://www.allbirds.com/ (3 found)
  Shopify              Ecommerce     100  header powered-by: Shopify
  Google Tag Manager   Tag manager   100  html "googletagmanager.com/gtm.js"
  Cloudflare           CDN           100  header cf-ray
python.org -> https://www.python.org/ (1 found)
  Nginx                Web server    100  header server: nginx
www.facebook.com: skipped: robots.txt disallows /
```

A few things worth noticing:

- `www.drupal.org` redirected to `new.drupal.org`, and `python.org` to `www.python.org`. The script read the new host's robots.txt before requesting the page.
- `www.facebook.com` has `User-agent: *` followed by `Disallow: /` in its robots.txt, so the script never requested the homepage.
- python.org shows only a web server. No CMS rule matched, which is a correct "not one of these" rather than a failure. Keep that distinction in your CSV.

The CSV keeps every piece of evidence, for example:

```plaintext
wordpress.org,https://wordpress.org/,ok,WordPress,CMS,100,"meta generator: WordPress 7.3-alpha-65904 | html ""/wp-content/plugins/"" | html ""/wp-includes/"""
www.allbirds.com,https://www.allbirds.com/,ok,Shopify,Ecommerce,100,"header powered-by: Shopify | html ""/cdn/shop/"""
```

## Common traps that give wrong answers

### 1. Not asking for HTML

`requests` sends `Accept: */*` by default. Some sites now pick the response format from the request headers. Same URL, same User-Agent as the script, two `Accept` headers, on 2026-12-04:

```shell
$ curl -s -A 'ExampleResearch/1.0 (admin@example.com)' -H 'Accept: */*' \
    -o /dev/null -w '%{content_type} %{size_download}\n' https://nextjs.org/
text/markdown; charset=utf-8 4696
$ curl -s -A 'ExampleResearch/1.0 (admin@example.com)' -H 'Accept: text/html' \
    -o /dev/null -w '%{content_type} %{size_download}\n' https://nextjs.org/
text/html; charset=utf-8 265452
```

The Markdown answer came with `vary: Accept` and `x-matched-path: /llms.md`. With `Accept: */*` the result also depended on the User-Agent: with mine it was Markdown every time I tried, with a few others it switched between HTML and Markdown. With a `text/html` Accept header it was HTML every time. My first version of the script had no `Accept` header and reported only Vercel for nextjs.org, because there was no `/_next/static/` in a Markdown file. Send a browser-like `Accept: text/html,...` and check `Content-Type` before matching HTML rules.

### 2. Trusting `RobotFileParser.read()`

`urllib.robotparser` is fine for parsing, but `read()` fetches the file itself with `urllib.request.urlopen`. That means the default `Python-urllib/3.x` User-Agent and no timeout argument. In the CPython source it treats 401 and 403 as "disallow all", and every other 4xx, **including 429 Too Many Requests**, as "allow all". [RFC 9309](https://www.rfc-editor.org/rfc/rfc9309) does say 4xx means the crawler MAY access the site (§2.3.1.3), while a 5xx or network error MUST be treated as complete disallow (§2.3.1.4). A 429 is a site telling you to slow down, so the script above fetches robots.txt with `requests`, skips the site on 401, 403 or 429, and only then calls `parse()`.

Also note: `can_fetch()` returns `False` for everything until `read()` or `parse()` has run. If every site comes back "disallowed", check that first.

### 3. Letting `requests` follow redirects for you

With the default `allow_redirects=True`, a redirect to another host (or to a disallowed path) is followed before you have read that host's robots.txt. Following redirects by hand costs a few lines and keeps each hop honest. Refuse redirects to `http://` too, unless you really need them.

### 4. Treating a weak signal as proof

`/wp-content/uploads/` on a page can mean WordPress, or it can mean a site built with another framework that only pulls images from a WordPress media library (headless WordPress). That is why that rule has confidence 50 while the generator tag has 100. Filter on 80 or more when you need near-certain matches.

### 5. Expecting a browser extension's answer

A browser extension sees what JavaScript loads after the page runs and every page you visit. One `requests.get()` sees only the first HTML of the homepage and its headers. Analytics or chat widgets injected by a tag manager, or tools used only on the checkout page, will not appear.

### 6. Mixing up "blocked" and "nothing found"

A 403, 429 or bot-check page is not "no CMS". Record the status and the reason, and do not retry a site that told you no. In the CSV above, `skipped` and `failed` rows are kept separate from `ok` rows with no matches.

If you also need the mail side of the same domains (SPF, DMARC, MX), that is a DNS question rather than an HTTP one; I covered it in an earlier post on [bulk SPF and DMARC checks](https://dev.to/justaduck_246c07523b5cd0d/bulk-spf-and-dmarc-check-for-a-list-of-domains-in-python-18j6).

## A hosted option for longer lists

There is a hosted version of this on Apify: [bulk-tech-stack-lookup](https://apify.com/justaduck/bulk-tech-stack-lookup). It runs on a schedule, needs no code, and exports CSV, JSON or Excel. See its Store page for the current price.

## FAQ

### How can I tell what CMS a website uses without an extension?

Open the page source and search for `generator`, `wp-content`, `_next/static` or `cdn.shopify.com`, then look at the response headers in your browser's network tab. The script above automates exactly that for a list of sites.

### Is it OK to check a website's tech stack with a script?

Reading a public homepage once, with an honest User-Agent, after checking robots.txt, is ordinary polite crawling. Respect `Disallow`, slow down, and stop on 403 or 429. You are still responsible for how you use the results.

### Why does my script find WordPress on a site that is not WordPress?

Usually because it matched `/wp-content/uploads/` alone. That path also shows up on sites that use WordPress only as a headless back end for images or posts. Require a stronger signal (generator tag, `/wp-includes/`, theme or plugin paths) before you call it WordPress.

### Why does my script miss Next.js or another framework?

Check the `Content-Type` you got back. If it is not `text/html`, the site may have served another format because of your `Accept` header. Also remember that `x-powered-by` can be switched off, so rely on asset paths like `/_next/static/` as well.

### Can I detect the CMS of thousands of sites with this?

Yes, but add concurrency carefully: a small worker pool, one request per second per host, and a per-run log of skipped and failed sites. At one second per request, a site with one redirect takes about four seconds in the single-threaded version.

Which signal has fooled your own detection script the most: generator tags, headless setups, or something else?

Disclosure: I built the Apify Actor mentioned in this post.
