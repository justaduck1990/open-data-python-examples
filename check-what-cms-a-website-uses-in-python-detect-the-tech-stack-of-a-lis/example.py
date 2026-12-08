# Check What CMS a Website Uses in Python: Detect the Tech Stack of a List of Sites
# Full write-up: https://dev.to/justaduck_246c07523b5cd0d/check-what-cms-a-website-uses-in-python-detect-the-tech-stack-of-a-list-of-sites-37ip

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
