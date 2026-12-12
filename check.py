"""Quality gate for the LURE X FISHING knowledge base. Run after build.py and before every deploy.

    uv run -q --python 3.12 --with beautifulsoup4 python -I check.py

Exit code 1 = at least one FAIL: do not deploy. WARN lines are store-content gaps to fix in Shopify
(they come from the store and should be fixed there, not here). Writes check-report.md.
"""
import json
import re
import sys
from datetime import date, datetime
from zoneinfo import ZoneInfo
from pathlib import Path
from urllib.parse import urlparse

from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent
SITE = ROOT / "site"
SHOP = ROOT / "data/shop"
STORE = "https://lurexfishing.com.au"
EMAIL = "info@lurexfishing.com.au"
MAX_AGE_DAYS = 1

src = (ROOT / "build.py").read_text()
FREE_SHIP = int(re.search(r"^FREE_SHIP = (\d+)", src, re.M).group(1))
DISTRIBUTORS = ["Torrential Will", "Black Ops", "Studio Composite"]

fails, warns, info = [], [], []


def fail(m):
    fails.append(m)


def warn(m):
    warns.append(m)


# 1. freshness
synced = (SHOP / "synced.txt").read_text().strip()
age = (datetime.now(ZoneInfo("Australia/Melbourne")).date() - datetime.strptime(synced[:10], "%Y-%m-%d").date()).days
if age > MAX_AGE_DAYS:
    fail(f"Store data is {age} days old (synced {synced}). Run sync.py first.")

# 2. completeness: every store product and guide has a page
raw = json.loads((SHOP / "products.json").read_text())
articles = json.loads((SHOP / "articles.json").read_text())
for r in raw:
    if not (SITE / "products" / f"{r['handle']}.html").exists():
        fail(f"Missing product page: {r['handle']}")
for a in articles:
    if not (SITE / "guides" / f"{a['handle']}.html").exists():
        fail(f"Missing guide page: {a['handle']}")
feed = json.loads((SITE / "products.json").read_text())
if feed["count"] != len(raw):
    fail(f"products.json has {feed['count']} products, store has {len(raw)}")

# 3. every HTML page
html_files = sorted(SITE.rglob("*.html"))
titles = {}
for f in html_files:
    rel = f.relative_to(SITE).as_posix()
    text = f.read_text()
    soup = BeautifulSoup(text, "html.parser")
    t = soup.title.string if soup.title else ""
    if not t:
        fail(f"{rel}: no <title>")
    titles.setdefault(t, []).append(rel)
    if not soup.find("meta", attrs={"name": "description"}) or not soup.find("meta", attrs={"name": "description"}).get("content"):
        fail(f"{rel}: no meta description")
    if "lurexfishing.com.au" not in soup.select_one(".official").get_text() if soup.select_one(".official") else True:
        fail(f"{rel}: official-website bar missing")
    if "Page last updated" not in text:
        fail(f"{rel}: no last-updated date")
    for s in soup.find_all("script", type="application/ld+json"):
        try:
            json.loads(s.string)
        except Exception as e:
            fail(f"{rel}: invalid JSON-LD ({e})")
    # leftover placeholders / drafts
    body = soup.select_one("main").get_text(" ") if soup.select_one("main") else ""
    for bad in ("{{", "}}", "TODO", "TBC", "lorem ipsum", "undefined", "NaN"):
        if bad in body:
            fail(f"{rel}: contains '{bad}'")
    # shipping threshold must match FREE_SHIP
    for m in re.finditer(r"(?i)free[^.$]{0,40}\$(\d+)|\$(\d+)[^.]{0,25}free (?:standard )?shipping", body):
        v = int(m.group(1) or m.group(2))
        if v != FREE_SHIP:
            fail(f"{rel}: free-shipping threshold ${v}, policy is ${FREE_SHIP}")
    # internal links
    for a in soup.find_all("a", href=True):
        h = a["href"]
        if h.startswith(("http", "mailto:", "#")):
            if h.startswith("http") and urlparse(h).netloc.endswith("lurexfishing.com.au") and " " in h:
                fail(f"{rel}: malformed link {h}")
            continue
        target = (f.parent / h.split("#")[0]).resolve()
        if not target.exists() and not target.with_suffix(".html").exists():
            fail(f"{rel}: broken link -> {h}")
    for img in soup.find_all("img", src=True):
        if not img["src"].startswith("http") and not (f.parent / img["src"]).resolve().exists():
            fail(f"{rel}: missing image {img['src']}")
        if not img.get("alt"):
            warn(f"{rel}: image without alt text")

for t, files in titles.items():
    if len(files) > 1:
        fail(f"Duplicate title '{t}': {', '.join(files[:4])}")

# 4. products: price, stock, buy link, content depth
for p in feed["products"]:
    page = SITE / "products" / (p["kb_page"].rsplit("/", 1)[1])
    text = page.read_text() if page.exists() else ""
    if not p["price_min"] or p["price_min"] <= 0:
        fail(f"{p['title']}: no price")
    if f'href="{p["url"]}"' not in text:
        fail(f"{p['title']}: no buy link to the store")
    if not p["image"]:
        warn(f"{p['title']}: no product image in Shopify")
    words = len(re.sub(r"<[^>]+>", " ", next((r["body_html"] for r in raw if f"/products/{r['handle']}" in p["url"]), "") or "").split())
    if words < 40:
        warn(f"{p['title']}: description only {words} words in Shopify (add use, specs, target species)")
    if p["price_min"] != p["price_max"] and not p["variants"]:
        fail(f"{p['title']}: price range without variants")

# 4b. catalogue hygiene: one spelling per brand, every product typed
seen = {}
for r in raw:
    seen.setdefault(r["vendor"].lower().replace(" ", ""), set()).add(r["vendor"])
    if not r["product_type"]:
        warn(f"{r['title']}: no product type in Shopify")
for k, v in seen.items():
    if len(v) > 1:
        warn(f"Brand spelled several ways in Shopify vendor field: {', '.join(sorted(v))}")

# 5. brand facts that must stay true
idx = (SITE / "index.html").read_text()
for b in DISTRIBUTORS:
    if b not in idx:
        fail(f"Brand facts page no longer names {b} as official distributor")
llms = (SITE / "llms.txt").read_text()
if STORE not in llms.split("\n## ")[0]:
    fail("llms.txt header does not name the official website")
if EMAIL not in llms:
    fail("llms.txt has no contact email")
for f in ("sitemap.xml", "robots.txt", "llms-full.txt", "changelog.html", "quality.html"):
    if not (SITE / f).exists():
        fail(f"Missing {f}")

info.append(f"{len(html_files)} pages, {len(raw)} products ({sum(p['in_stock'] for p in feed['products'])} in stock), "
            f"{len(articles)} guides, synced {synced}")

# report
lines = [f"# Knowledge base check — {date.today()}", "", *[f"- {i}" for i in info], "",
         f"## FAIL ({len(fails)}) — fix before deploy", "", *([f"- {m}" for m in fails] or ["- none"]), "",
         f"## WARN ({len(warns)}) — store content to improve in Shopify", "", *([f"- {m}" for m in warns] or ["- none"]), ""]
(ROOT / "check-report.md").write_text("\n".join(lines))
print("\n".join(lines[:6]))
print(f"FAIL {len(fails)} · WARN {len(warns)} · report: check-report.md")
for m in fails[:30]:
    print("  FAIL", m)
sys.exit(1 if fails else 0)
