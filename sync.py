"""Pull the whole LURE X store into data/shop/ from public storefront endpoints (no API key).

Run:  uv run -q --python 3.12 --with beautifulsoup4 --with markdownify python -I sync.py

Writes data/shop/products.json, collections.json, articles.json, pages.json, synced.txt.
build.py reads these. Run it daily before build.py.
"""
import datetime as dt
from zoneinfo import ZoneInfo
import json
import re
import subprocess
import time
from pathlib import Path

from bs4 import BeautifulSoup
from markdownify import markdownify

STORE = "https://lurexfishing.com.au"
OUT = Path(__file__).resolve().parent / "data/shop"
UA = "LUREX-KB-sync/1.0"

# store pages worth republishing (shipping and FAQ pages are written by hand in content/policies.md)
PAGES = ["our-story", "warranty-authenticity", "returns-policy", "concierge",
         "rewards", "app-support"]   # customer-care is only a link hub
# collections that are merchandising, not categories
SKIP_COLLECTIONS = {"new-arrivals", "featured-stoist"}


def get(url, tries=7):
    """Polite fetch: one request per second, long back-off on 429 rate limits."""
    for i in range(tries):
        time.sleep(1.0)
        r = subprocess.run(["curl", "-sL", "-A", UA, "-w", "\n%{http_code}", url], capture_output=True)
        body, _, code = r.stdout.decode("utf-8", "replace").rpartition("\n")
        if code == "200":
            return body
        time.sleep(10 * (i + 1) if code == "429" else 3)
    raise RuntimeError(f"fetch failed ({code}): {url}")


def to_md(node):
    for t in node.select("script,style,form,noscript,svg,iframe,button,input,select"):
        t.decompose()
    text = markdownify(str(node), heading_style="ATX", bullets="-")
    text = re.sub(r"\(//", "(https://", text)
    text = re.sub(r"\]\(/(?!/)", f"]({STORE}/", text)          # site-relative links -> absolute
    text = re.sub(r"[ \t]+\n", "\n", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def meta(soup, prop):
    t = soup.find("meta", attrs={"property": prop}) or soup.find("meta", attrs={"name": prop})
    return t["content"].strip() if t and t.get("content") else ""


def products():
    allp, page = [], 1
    while True:
        batch = json.loads(get(f"{STORE}/products.json?limit=250&page={page}"))["products"]
        if not batch:
            return allp
        allp += batch
        page += 1


def collections():
    cols = json.loads(get(f"{STORE}/collections.json?limit=250"))["collections"]
    out = []
    for c in cols:
        if c["handle"] in SKIP_COLLECTIONS:
            continue
        # collection products.json is rate limited for bots, so read the paginated collection page
        handles, page = [], 1
        while page < 30:
            main = BeautifulSoup(get(f"{STORE}/collections/{c['handle']}?page={page}"), "html.parser").select_one("main")
            for t in main.select("[id*=shopify-section-sections]"):
                t.decompose()
            new = []
            for a in main.select('a[href*="/products/"]'):
                h = re.search(r"/products/([^?#/]+)", a["href"]).group(1)
                if h not in handles and h not in new:
                    new.append(h)
            if not new:
                break
            handles += new
            page += 1
        desc = to_md(BeautifulSoup(c.get("description") or "", "html.parser")) if c.get("description") else ""
        out.append({"handle": c["handle"], "title": c["title"], "description_md": desc, "products": handles})
    return out


def articles():
    locs = re.findall(r"<loc>([^<]+)</loc>", get(f"{STORE}/sitemap_articles_1.xml"))
    out = []
    for url in locs:
        if "/blogs/" not in url:
            continue
        soup = BeautifulSoup(get(url), "html.parser")
        body = soup.select_one(".article-content")
        if body is None:
            print("  no body:", url)
            continue
        # product cards carry prices that go stale: keep the product name and link only
        for a in body.select('a[href*="/products/"]'):
            img = a.find("img")
            if img is not None:
                link = soup.new_tag("a", href=a["href"].split("?")[0])
                link.string = img.get("alt") or a["href"].rsplit("/", 1)[1]
                para = soup.new_tag("p")
                para.append(link)
                a.replace_with(para)
        for a in body.select('a[href^="#"]'):
            a.decompose()
        h1 = soup.find("h1")
        out.append({
            "handle": url.rstrip("/").rsplit("/", 1)[1], "url": url,
            "title": (h1.get_text(" ", strip=True) if h1 else meta(soup, "og:title")),
            "description": meta(soup, "description") or meta(soup, "og:description"),
            "published": meta(soup, "article:published_time")[:10],
            "image": meta(soup, "og:image"),
            "body_md": re.sub(r"\n+(Share|Used in this guide)\s*$", "", to_md(body).replace("Used in this guide\n", "")),
        })
    return out


def pages():
    out = []
    for h in PAGES:
        url = f"{STORE}/pages/{h}"
        soup = BeautifulSoup(get(url), "html.parser")
        main = soup.select_one("main") or soup.body
        for t in main.select("header,footer,nav,[id*=shopify-section-sections]"):
            t.decompose()
        out.append({"handle": h, "url": url, "title": re.split(r"\s[–|]\s", meta(soup, "og:title"))[0].strip(),
                    "description": meta(soup, "description"), "body_md": to_md(main)})
    return out


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for name, fn in [("products", products), ("collections", collections), ("articles", articles), ("pages", pages)]:
        data = fn()
        (OUT / f"{name}.json").write_text(json.dumps(data, ensure_ascii=False, indent=1))
        print(f"{name}: {len(data)}")
    (OUT / "synced.txt").write_text(dt.datetime.now(ZoneInfo("Australia/Melbourne")).date().isoformat())
