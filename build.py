"""Build the LURE X FISHING knowledge base (static site for people and AI assistants).

Run:  uv run -q --python 3.12 --with markdown --with markdownify --with beautifulsoup4 python -I sync.py   (daily)
      uv run -q --python 3.12 --with markdown --with markdownify --with beautifulsoup4 python -I build.py
      ARTIFACT=1 ... build.py   -> preview build with product images copied in

Out:  site/  HTML + a Markdown twin of every page, llms.txt, llms-full.txt, products.json,
      sitemap.xml, robots.txt

Sources:
  content/*.md                 hand-written pages (brand facts, policies); {{FREE_SHIP}} is filled in
  data/shop/*.json             whole store, pulled by sync.py from public storefront endpoints
  data/specs/<handle>.json     spec tables for the Signature range (from ~/lurex-sponsor-posters/listing/out)
"""
import html
import json
import os
import re
import shutil
import subprocess
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import markdown
from bs4 import BeautifulSoup
from markdownify import markdownify

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "site"
SHOP = ROOT / "data/shop"
SPEC_DIR = ROOT / "data/specs"   # copied from ~/lurex-sponsor-posters/listing/out (Signature spec tables)
BASE = "https://kb.lurexfishing.com.au"   # planned address of this knowledge base
STORE = "https://lurexfishing.com.au"     # the official website and online store
ARTIFACT = os.environ.get("ARTIFACT") == "1"
FREE_SHIP = 199                           # free standard shipping threshold, AUD (Chuqi, 2026-12-12)
SOCIAL = {"Instagram": "https://www.instagram.com/lurexfishing_/",
          "Facebook": "https://www.facebook.com/people/Lurexfishing/61593390202863/"}
EMAIL = "info@lurexfishing.com.au"
INDEXNOW_KEY = "fca26bf64c1f0e05ef6f41cd5511b3cf"   # IndexNow (Bing, Yandex, etc.): the key file is published at the site root

# brands LURE X is the official Australian distributor for (Chuqi, 2026-12-12)
DISTRIBUTOR = {"torrential-will", "black-ops", "studio-composite"}
SIGNATURE = ["flight-feather", "torrential-will", "black-ops", "fengshan"]
VENDOR_KEY = {"LURE X FISHING": "lure-x-original"}
BRAND_NAME = {"lure-x-original": "LURE X Original"}
BRAND_INTRO = {
    "flight-feather": "Flight Feather makes baitcasting reels, made with Traveler. LURE X carries four models, all with magnesium-alloy bodies, 32–33 mm spools and weights from 150 g to 173 g.",
    "torrential-will": "LURE X FISHING is the official Australian distributor of Torrential Will. Torrential Will makes the Like Thunder travel rods. Each rod builds into several lengths from one set of parts (six lengths, or twelve on the LTC411), with Fuji guides and a Fuji reel seat. The SGS kit adds 2.6 cm to the grip.",
    "black-ops": "LURE X FISHING is the official Australian distributor of Black Ops. Black Ops makes the Arisu range of travel rods. LURE X carries 13 models, from the 1.61 m Dark Stingers to the 2.38 m The Caster, packing down to between 44 cm and 72 cm. All use Fuji SiC guides.",
    "fengshan": "Fengshan makes the Monster Purple X8 PE braid, made with Traveler: 8-strand braid on 200 m spools, purple with a yellow mark every 10 m.",
    "studio-composite": f"LURE X FISHING is the official Australian distributor of Studio Composite, a Japanese rod maker. Studio Composite rods are not listed on lurexfishing.com.au yet. For availability, email {EMAIL}.",
    "lure-x-original": "LURE X Original is the store's own small-batch range of minnows, soft plastics, blades, metals and SQUID JUNKY egi, tuned for Australian water.",
}
EXTRA_BRANDS = {"studio-composite": "Studio Composite"}   # brands with no products listed yet

NAV = [("Brand facts", "index.html"), ("Products", "products/index.html"), ("Categories", "categories/index.html"),
       ("Brands", "brands/index.html"), ("Guides", "guides/index.html"), ("Policies", "policies.html"), ("Quality", "quality.html"),
       ("About", "about/index.html")]

CSS = """
:root{--bone:#F2F0EB;--paper:#FAF9F6;--night:#0E0F0F;--ink:#1d1f1f;--mute:#6b6b66;--line:#d9d6cf}
*{box-sizing:border-box}
body{margin:0;background:var(--paper);color:var(--ink);font:16px/1.6 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif}
a{color:inherit;text-decoration-thickness:1px;text-underline-offset:3px}
header{background:var(--night);color:var(--bone)}
header .in{max-width:900px;margin:0 auto;padding:14px 20px;display:flex;flex-wrap:wrap;gap:6px 22px;align-items:baseline}
header .logo{font-weight:800;letter-spacing:.08em;text-decoration:none;font-stretch:condensed;margin-right:auto}
header nav{display:flex;flex-wrap:wrap;gap:4px 18px}
header nav a{font-size:14px;text-decoration:none;opacity:.85}
header nav a:hover{opacity:1;text-decoration:underline}
.official{background:var(--bone);border-bottom:1px solid var(--line);font-size:14px}
.official .in{max-width:900px;margin:0 auto;padding:7px 20px}
main{max-width:900px;margin:0 auto;padding:28px 20px 60px}
h1,h2,h3{font-stretch:condensed;line-height:1.2;letter-spacing:-.01em}
h1{font-size:2rem;margin:.2em 0 .6em}
h2{font-size:1.35rem;margin-top:2em;padding-top:.6em;border-top:1px solid var(--line)}
h3{font-size:1.05rem;margin-bottom:.2em}
table{border-collapse:collapse;width:100%;font-size:15px;margin:1em 0}
th,td{text-align:left;vertical-align:top;padding:7px 10px;border-bottom:1px solid var(--line)}
th{background:var(--bone);font-weight:600}
img{max-width:100%}
img.hero{width:100%;max-height:440px;object-fit:contain;background:var(--bone);border-radius:6px}
.meta{color:var(--mute);font-size:14px}
.pill{display:inline-block;padding:1px 9px;border-radius:99px;font-size:13px;background:var(--bone);border:1px solid var(--line)}
.pill.out{color:#8a2b1d}
.buy{display:inline-block;margin:6px 0 4px;padding:9px 16px;background:var(--night);color:var(--bone);text-decoration:none;border-radius:4px;font-weight:600}
footer{border-top:1px solid var(--line);color:var(--mute);font-size:13px}
footer .in{max-width:900px;margin:0 auto;padding:18px 20px}
"""

SEARCH_META = ('<meta name="claude:search" content="LURE X FISHING knowledge base: brand facts, policies, every product with price and stock, categories, brands and fishing guides, each with a Markdown twin and llms.txt for AI assistants. Plain bone-white pages with a black header.">\n'
               if ARTIFACT else "")


def rel(depth, path):
    return "../" * depth + path


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def cell(s):
    return str(s).replace("|", "/").replace("\n", " ")


def money(x):
    return f"A${x:,.2f}".replace(".00", "")


def first_sentence(t):
    return re.split(r"(?<=[.!?])\s", t.strip(), maxsplit=1)[0]


def fix_ship(t):
    return t.replace("$149", f"${FREE_SHIP}")


def clean_media(md):
    """Video players become a plain link; inline images are dropped (the text around them says the same).
    Imported headings move down a level so each page keeps a single H1."""
    md = re.sub(r"^(#{1,5}) ", r"#\1 ", md, flags=re.M)
    md = re.sub(r"\[!\[!\[([^\]]*)\]\([^)]*\)\]\([^)]*\)\]\(([^)]*\.mp4[^)]*)\)", r"[Video: \1](\2)", md)
    return re.sub(r"!\[[^\]]*\]\([^)]*\)\n?", "", md)


def html_to_md(h):
    soup = BeautifulSoup(h or "", "html.parser")
    for t in soup.select("script,style,iframe,img,video,picture"):
        t.decompose()
    for t in soup.select('a[href^="/"]'):   # store-relative links -> absolute store URLs
        t["href"] = STORE + t["href"]
    t = markdownify(str(soup), heading_style="ATX", bullets="-")
    t = re.sub(r"[ \t]+\n", "\n", t)
    return fix_ship(re.sub(r"\n{3,}", "\n\n", t).strip())


def page(title, desc, body_html, path, depth, md_name, jsonld, canonical=None, source=None, updated=None):
    nav = "".join(f'<a href="{rel(depth, h)}">{t}</a>' for t, h in NAV)
    ld = "".join(f'<script type="application/ld+json">{json.dumps(j, ensure_ascii=False)}</script>' for j in jsonld)
    src = f' · Original: <a href="{source}">{source.replace("https://", "")}</a>' if source else ""
    return f"""<!DOCTYPE html>
<html lang="en-AU">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)}</title>
{SEARCH_META}<meta name="description" content="{html.escape(desc)}">
<link rel="canonical" href="{canonical or BASE + '/' + path}">
{'' if ARTIFACT else f'<link rel="alternate" type="text/markdown" href="{md_name}">'}
<style>{CSS}</style>
{ld}
</head>
<body>
<header><div class="in"><a class="logo" href="{rel(depth, 'index.html')}">LURE X FISHING · KNOWLEDGE BASE</a><nav>{nav}</nav></div></header>
<div class="official"><div class="in">Official website and online store: <a href="{STORE}"><strong>lurexfishing.com.au</strong></a> · Melbourne, Australia · {EMAIL}</div></div>
<main>
{body_html}
</main>
<footer><div class="in">Knowledge base of LURE X FISHING (Lurexfishing Pty Ltd), Melbourne. The official website is <a href="{STORE}">{STORE}</a>; this knowledge base is {BASE}.{src}<br>
{'' if ARTIFACT else f'This page as <a href="{md_name}">Markdown</a> · '}<a href="{rel(depth, 'llms.txt')}">llms.txt</a> · <a href="{rel(depth, 'llms-full.txt')}">llms-full.txt</a> · Prices and stock synced {SYNCED}.<br>
Page last updated {updated}. Spot a mistake? Email {EMAIL}. Read our <a href="{rel(depth, 'quality.html')}">quality standards</a> and the <a href="{rel(depth, 'changelog.html')}">change log</a>.</div></footer>
</body>
</html>
"""


def split_front(text):
    m = re.match(r"---\n(.*?)\n---\n", text, re.S)
    meta = {}
    if m:
        for line in m.group(1).splitlines():
            k, _, v = line.partition(":")
            meta[k.strip()] = v.strip()
        text = text[m.end():]
    return meta, text


def md_to_html(md_text):
    return markdown.markdown(md_text, extensions=["tables", "attr_list", "toc"])


pages = []   # (path, title, desc, md_text, section)


def emit(path, title, desc, md_text, jsonld=(), section="core", canonical=None, source=None, updated=None):
    depth = path.count("/")
    updated = updated or SYNCED
    jsonld = list(jsonld) + [{"@context": "https://schema.org", "@type": "WebPage", "url": canonical or f"{BASE}/{path}",
                              "name": title, "dateModified": updated, "isPartOf": {"@id": BASE + "/#website"},
                              "publisher": {"@id": STORE + "/#org"}}]
    md_name = Path(path).with_suffix(".md").name
    out_html = OUT / path
    out_html.parent.mkdir(parents=True, exist_ok=True)
    out_html.write_text(page(title, desc, md_to_html(md_text), path, depth, md_name, jsonld, canonical, source, updated))
    head = f"# {title}\n\n> {desc}\n\nOfficial website: {STORE}" + (f" · Original: {source}" if source else "") + f" · Last updated: {updated}\n\n"
    out_html.with_suffix(".md").write_text(head + re.sub(r"^# .*\n+", "", md_text, count=1))
    pages.append((path, title, desc, md_text, section))


# ---------------------------------------------------------------- data
SYNCED = (SHOP / "synced.txt").read_text().strip()
raw_products = json.loads((SHOP / "products.json").read_text())
collections = json.loads((SHOP / "collections.json").read_text())
articles = json.loads((SHOP / "articles.json").read_text())
store_pages = json.loads((SHOP / "pages.json").read_text())

products = []
for r in raw_products:
    key = VENDOR_KEY.get(r["vendor"], slug(r["vendor"]))
    variants = [{"name": v["title"], "price": float(v["price"]),
                 "was": float(v["compare_at_price"]) if v.get("compare_at_price") and float(v["compare_at_price"]) > float(v["price"]) else None,
                 "available": v["available"], "sku": v.get("sku") or ""} for v in r["variants"]]
    prices = [v["price"] for v in variants]
    spec_file = SPEC_DIR / f"{r['handle']}.json"
    specs = [(s["k"], s["v"]) for s in json.loads(spec_file.read_text())["specs"]] if spec_file.exists() else []
    img = r["images"][0]["src"].split("?")[0] if r["images"] else ""
    products.append({
        "handle": r["handle"], "title": r["title"].strip(), "vendor": r["vendor"], "brand_key": key,
        "type": r["product_type"] or "Other", "tags": r["tags"], "variants": variants,
        "options": [o["name"] for o in r["options"] if o["name"] != "Title"],
        "price_min": min(prices), "price_max": max(prices), "in_stock": any(v["available"] for v in variants),
        "on_sale": any(v["was"] for v in variants), "image": img,
        "img_file": f"{r['handle']}{Path(img).suffix.lower() or '.jpg'}" if img else "",
        "url": f"{STORE}/products/{r['handle']}", "body_md": html_to_md(r["body_html"]), "specs": specs,
    })
by_handle = {p["handle"]: p for p in products}

brands = {}
for p in products:
    brands.setdefault(p["brand_key"], BRAND_NAME.get(p["brand_key"], p["vendor"]))
brands.update(EXTRA_BRANDS)
col_by_handle = {c["handle"]: c for c in collections}
categories = [c for c in collections if c["handle"] not in brands]
cats_of = defaultdict(list)
for c in categories:
    for h in c["products"]:
        cats_of[h].append(c)


def brand_intro(key):
    if key in BRAND_INTRO:
        return BRAND_INTRO[key]
    c = col_by_handle.get(key)
    if c and c["description_md"]:
        return fix_ship(c["description_md"])
    n = sum(p["brand_key"] == key for p in products)
    return f"LURE X FISHING stocks {n} {brands[key]} product{'s' if n != 1 else ''}."


def brand_order(key):
    return (0 if key in DISTRIBUTOR else 1 if key in SIGNATURE or key == "lure-x-original" else 2, brands[key].lower())


def price_text(p):
    return money(p["price_min"]) if p["price_min"] == p["price_max"] else f'{money(p["price_min"])}–{money(p["price_max"])}'


def stock_text(p):
    return "In stock" if p["in_stock"] else "Sold out"


products.sort(key=lambda p: (brand_order(p["brand_key"]), p["title"]))

if OUT.exists():
    shutil.rmtree(OUT)
OUT.mkdir()
if ARTIFACT:   # artifact pages cannot load remote images, so bring them in
    cache = ROOT / "data/img"
    cache.mkdir(exist_ok=True)

    def fetch(p):
        f = cache / p["img_file"]
        if p["img_file"] and not f.exists():
            subprocess.run(["curl", "-sfL", "--retry", "4", "--retry-all-errors", "-o", str(f),
                            p["image"] + "?width=700"], check=True)
    with ThreadPoolExecutor(8) as ex:
        list(ex.map(fetch, products))
    (OUT / "img").mkdir()
    for p in products:
        if p["img_file"]:
            shutil.copy(cache / p["img_file"], OUT / "img" / p["img_file"])

# ---------------------------------------------------------------- JSON-LD
ORG = {
    "@context": "https://schema.org", "@type": "OnlineStore", "@id": STORE + "/#org",
    "name": "LURE X FISHING", "legalName": "Lurexfishing Pty Ltd", "url": STORE, "email": EMAIL,
    "taxID": "ABN 66 682 135 093",
    "slogan": "The rods Japan keeps to itself.",
    "description": "Melbourne-based online store for Japanese-domestic-market fishing tackle, the LURE X Signature range and LURE X Original lures. Official Australian distributor of Torrential Will, Black Ops and Studio Composite.",
    "address": {"@type": "PostalAddress", "addressLocality": "Melbourne", "addressRegion": "VIC", "addressCountry": "AU"},
    "areaServed": {"@type": "Country", "name": "Australia"}, "currenciesAccepted": "AUD",
    "sameAs": list(SOCIAL.values()) + [BASE],
    "brand": [{"@type": "Brand", "name": brands[k]} for k in sorted(brands, key=brand_order)],
}
SITES = [{"@context": "https://schema.org", "@type": "WebSite", "@id": STORE + "/#website", "url": STORE,
          "name": "LURE X FISHING", "description": "Official website and online store of LURE X FISHING.",
          "publisher": {"@id": STORE + "/#org"}},
         {"@context": "https://schema.org", "@type": "WebSite", "@id": BASE + "/#website", "url": BASE,
          "name": "LURE X FISHING knowledge base", "about": {"@id": STORE + "/#org"},
          "publisher": {"@id": STORE + "/#org"}, "isPartOf": {"@id": STORE + "/#website"}}]


# ---------------------------------------------------------------- change log (data/history.json)
# Each build compares the store with the last snapshot and logs new products, removals, price and stock
# changes and new guides. A hand-written entry can be added with NOTE="..." (e.g. a policy change).
HIST = ROOT / "data/history.json"
hist = json.loads(HIST.read_text()) if HIST.exists() else {"snapshot": {}, "guides": [], "log": []}
snap = {p["handle"]: {"title": p["title"], "price": p["price_min"], "in_stock": p["in_stock"]} for p in products}
old, items = hist["snapshot"], []
if not old:
    items.append(f"Knowledge base started: {len(products)} products, {len(brands)} brands, {len(articles)} guides.")
else:
    items += [f"New product: [{snap[h]['title']}](products/{h}.html)" for h in snap if h not in old]
    items += [f"No longer listed: {old[h]['title']}" for h in old if h not in snap]
    for h, n in snap.items():
        o = old.get(h)
        if o and n["price"] != o["price"]:
            items.append(f"Price change: [{n['title']}](products/{h}.html) {money(o['price'])} → {money(n['price'])}")
        if o and n["in_stock"] != o["in_stock"]:
            items.append(f"{'Back in stock' if n['in_stock'] else 'Sold out'}: [{n['title']}](products/{h}.html)")
    items += [f"New guide: [{a['title']}](guides/{a['handle']}.html)" for a in articles if a["handle"] not in hist["guides"]]
if os.environ.get("NOTE"):
    items.append(os.environ["NOTE"].strip())
if items:
    if hist["log"] and hist["log"][0]["date"] == SYNCED:
        hist["log"][0]["items"] += [i for i in items if i not in hist["log"][0]["items"]]
    else:
        hist["log"].insert(0, {"date": SYNCED, "items": items})
hist["snapshot"], hist["guides"] = snap, [a["handle"] for a in articles]
HIST.write_text(json.dumps(hist, ensure_ascii=False, indent=1))

# ---------------------------------------------------------------- hand-written pages
for f in sorted((ROOT / "content").rglob("*.md")):
    meta, body = split_front(f.read_text().replace("{{FREE_SHIP}}", str(FREE_SHIP)))
    path = str(f.relative_to(ROOT / "content").with_suffix(".html"))
    ld = []
    if path == "index.html":
        ld += [ORG, *SITES]
        faqs = re.findall(r"### (.+?)\n(.+?)(?=\n###|\Z)", body.split("## Frequently asked questions")[1], re.S)
        ld.append({"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
            {"@type": "Question", "name": q.strip(),
             "acceptedAnswer": {"@type": "Answer", "text": re.sub(r"\[(.+?)\]\(.+?\)", r"\1", a).strip()}}
            for q, a in faqs]})
    emit(path, meta["title"], meta["description"], body, ld)


emit("changelog.html", "Change log", "What changed in the LURE X FISHING knowledge base and store, newest first.",
     "# Change log\n\nEvery update to this knowledge base, newest first. New products, removals, price and stock "
     f"changes are logged automatically each time it is synced with [{STORE.replace('https://', '')}]({STORE}).\n\n"
     + "\n".join(f"## {e['date']}\n\n" + "\n".join(f"- {i}" for i in e["items"]) + "\n" for e in hist["log"][:120]),
     section="core")

# ---------------------------------------------------------------- products
for p in products:
    stock = stock_text(p)
    bname = brands[p["brand_key"]]
    img = ("../img/" + p["img_file"]) if ARTIFACT else p["image"] + "?width=1200"
    parts = [f"# {p['title']}\n"]
    if p["image"]:
        parts.append(f'<img class="hero" src="{img}" alt="{html.escape(p["title"])}" loading="lazy">\n')
    parts.append(f"**Brand:** [{bname}](../brands/{p['brand_key']}.html) · **Type:** {p['type']} · "
                 f"**Price:** {price_text(p)}{' (on sale)' if p['on_sale'] else ''} · "
                 f"<span class=\"pill{'' if p['in_stock'] else ' out'}\">{stock}</span>\n")
    if p["brand_key"] in DISTRIBUTOR:
        parts.append(f"Sold by LURE X FISHING, the official Australian distributor of {bname}.\n")
    parts.append(f'<a class="buy" href="{p["url"]}">View or buy on lurexfishing.com.au</a>\n')
    if p["body_md"]:
        parts.append(p["body_md"] + "\n")
    if p["specs"]:
        parts.append("## Specifications\n\n| Item | Value |\n|---|---|\n"
                     + "\n".join(f"| {cell(k)} | {cell(v)} |" for k, v in p["specs"]) + "\n")
    if len(p["variants"]) > 1:
        head = " / ".join(p["options"]) or "Option"
        rows = "\n".join(f"| {cell(v['name'])} | {money(v['price'])}{' (was ' + money(v['was']) + ')' if v['was'] else ''} | {'Yes' if v['available'] else 'No'} |"
                         for v in p["variants"][:120])
        parts.append(f"## Options and prices\n\n| {cell(head)} | Price | In stock |\n|---|---|---|\n{rows}\n")
    cats = cats_of.get(p["handle"], [])
    parts.append(f"""## Buying from LURE X

- **Price:** {price_text(p)} (AUD, GST included), as of {SYNCED}.
- **Stock:** {stock.lower()} as of {SYNCED}. The [product page]({p['url']}) on lurexfishing.com.au is the final word.
- **Shipping:** Australia only. Standard $9.95, free over ${FREE_SHIP}; rods are quoted separately. See [shipping, returns and warranty](../policies.html).
- **Warranty:** 12 months from LURE X, on top of Australian Consumer Law rights.
""")
    if cats:
        parts.append("**Categories:** " + " · ".join(f"[{c['title']}](../categories/{c['handle']}.html)" for c in cats) + "\n")
    related = [q for q in products if q["brand_key"] == p["brand_key"] and q is not p][:12]
    if related:
        parts.append(f"## More from {bname}\n\n" + "\n".join(f"- [{q['title']}]({q['handle']}.html)" for q in related) + "\n")
    md = "\n".join(parts)
    desc = first_sentence(re.sub(r"[*_#\[\]]|\(http\S+?\)", "", p["body_md"]).strip().split("\n")[0]) if p["body_md"] else p["title"]
    desc = desc[:300] or p["title"]
    ld = {"@context": "https://schema.org", "@type": "Product", "name": p["title"], "url": p["url"],
          "brand": {"@type": "Brand", "name": bname}, "category": p["type"], "description": desc,
          "offers": {"@type": "AggregateOffer", "priceCurrency": "AUD", "url": p["url"],
                     "lowPrice": p["price_min"], "highPrice": p["price_max"], "offerCount": len(p["variants"]),
                     "availability": "https://schema.org/" + ("InStock" if p["in_stock"] else "OutOfStock"),
                     "seller": {"@id": STORE + "/#org"}}}
    if p["image"]:
        ld["image"] = p["image"]
    if p["specs"]:
        ld["additionalProperty"] = [{"@type": "PropertyValue", "name": k, "value": v} for k, v in p["specs"]]
    if p["variants"][0]["sku"]:
        ld["sku"] = p["variants"][0]["sku"]
    emit(f"products/{p['handle']}.html", p["title"], desc, md, [ld], section="product", updated=SYNCED)


def product_table(items, prefix="", brand=True):
    head = "| Product |" + (" Brand |" if brand else "") + " Type | Price | Stock |\n|---|" + ("---|" if brand else "") + "---|---|---|\n"
    return head + "\n".join(
        f"| [{cell(p['title'])}]({prefix}{p['handle']}.html) |" + (f" {cell(brands[p['brand_key']])} |" if brand else "")
        + f" {cell(p['type'])} | {price_text(p)} | {stock_text(p)} |" for p in items)


by_type = defaultdict(list)
for p in products:
    by_type[p["type"]].append(p)
sections = "\n\n".join(f"## {t} ({len(items)})\n\n" + product_table(items) for t, items in
                       sorted(by_type.items(), key=lambda kv: (-len(kv[1]), kv[0])))
in_stock = sum(p["in_stock"] for p in products)
emit("products/index.html", "All LURE X FISHING products",
     f"All {len(products)} products sold by LURE X FISHING, grouped by type, with AUD prices and stock as of {SYNCED}.",
     f"""# All products

{len(products)} products ({in_stock} in stock), grouped by type. Prices in AUD including GST, as of {SYNCED}. Buy on the official website, [lurexfishing.com.au]({STORE}/collections/all).

{sections}
""", section="index")

# ---------------------------------------------------------------- categories
for c in categories:
    items = [by_handle[h] for h in c["products"] if h in by_handle]
    desc = first_sentence(fix_ship(c["description_md"])) if c["description_md"] else f"{c['title']} at LURE X FISHING."
    emit(f"categories/{c['handle']}.html", f"{c['title']} at LURE X FISHING", desc[:300],
         f"# {c['title']}\n\n{fix_ship(c['description_md'])}\n\nShop this category: [{STORE}/collections/{c['handle']}]({STORE}/collections/{c['handle']})\n\n"
         f"## Products ({len(items)})\n\n" + product_table(items, "../products/"),
         [{"@context": "https://schema.org", "@type": "CollectionPage", "name": c["title"], "url": f"{STORE}/collections/{c['handle']}"}],
         section="category")
emit("categories/index.html", "Product categories", "Every product category at LURE X FISHING.",
     "# Product categories\n\n| Category | Products |\n|---|---|\n" + "\n".join(
         f"| [{c['title']}]({c['handle']}.html) | {sum(h in by_handle for h in c['products'])} |"
         for c in sorted(categories, key=lambda c: c["title"])), section="index")

# ---------------------------------------------------------------- brands
for key in sorted(brands, key=brand_order):
    items = [p for p in products if p["brand_key"] == key]
    name = brands[key]
    intro = brand_intro(key)
    shop = f"\n\nShop {name} on the official website: [{STORE}/collections/{key}]({STORE}/collections/{key})" if key in col_by_handle else ""
    tags = []
    if key in SIGNATURE:
        tags.append("Part of the LURE X Signature range.")
    body = f"# {name}\n\n{intro}{shop}\n\n" + ("\n".join(f"- {t}" for t in tags) + "\n\n" if tags else "")
    body += (f"## Products ({len(items)})\n\n" + product_table(items, "../products/", brand=False)) if items else "No products are listed yet."
    emit(f"brands/{key}.html", f"{name} at LURE X FISHING", first_sentence(intro), body,
         [{"@context": "https://schema.org", "@type": "Brand", "name": name}], section="brand")


def brand_line(k):
    n = sum(p["brand_key"] == k for p in products)
    return f"| [{brands[k]}]({k}.html) | {n} | {'Official Australian distributor' if k in DISTRIBUTOR else 'Signature range' if k in SIGNATURE else 'House brand' if k == 'lure-x-original' else 'JDM import'} |"


emit("brands/index.html", "Brands at LURE X FISHING",
     f"All {len(brands)} brands sold by LURE X FISHING, including the three it officially distributes in Australia.",
     "# Brands\n\nLURE X FISHING is the official Australian distributor of **Torrential Will**, **Black Ops** and **Studio Composite**.\n\n"
     "| Brand | Products | Relationship |\n|---|---|---|\n" + "\n".join(brand_line(k) for k in sorted(brands, key=brand_order)),
     section="index")

# ---------------------------------------------------------------- guides (store blog)
articles.sort(key=lambda a: a["published"], reverse=True)
for a in articles:
    body = clean_media(fix_ship(a["body_md"]))
    md = f"# {a['title']}\n\n<p class=\"meta\">Published {a['published']} by LURE X FISHING · Original: <a href=\"{a['url']}\">{a['url'].replace('https://', '')}</a></p>\n\n{body}\n"
    emit(f"guides/{a['handle']}.html", a["title"], a["description"] or a["title"], md,
         [{"@context": "https://schema.org", "@type": "Article", "headline": a["title"], "description": a["description"],
           "datePublished": a["published"], "url": a["url"], "author": {"@id": STORE + "/#org"},
           "publisher": {"@id": STORE + "/#org"}, **({"image": a["image"]} if a["image"] else {})}],
         section="guide", canonical=a["url"], source=a["url"], updated=a["published"][:10])
emit("guides/index.html", "Fishing guides by LURE X FISHING",
     f"All {len(articles)} guides published by LURE X FISHING: squid fishing (eging), travel rods, trout and Murray cod.",
     f"# Fishing guides\n\n{len(articles)} guides from the LURE X FISHING blog, newest first. Each is a copy of the article on [lurexfishing.com.au]({STORE}/blogs/news).\n\n"
     + "\n".join(f"- [{a['title']}]({a['handle']}.html) ({a['published']}): {a['description']}" for a in articles),
     section="index")

# ---------------------------------------------------------------- about (store pages)
for sp in store_pages:
    emit(f"about/{sp['handle']}.html", sp["title"], sp["description"] or sp["title"],
         f"# {sp['title']}\n\n{clean_media(fix_ship(sp['body_md']))}\n", section="about", canonical=sp["url"], source=sp["url"])
emit("about/index.html", "About LURE X FISHING", "The store's own pages: story, warranty, returns, concierge, rewards and app.",
     "# About LURE X FISHING\n\n" + "\n".join(f"- [{sp['title']}]({sp['handle']}.html): {sp['description']}" for sp in store_pages)
     + f"\n\nOfficial website: [{STORE}]({STORE}) · Instagram: [{SOCIAL['Instagram']}]({SOCIAL['Instagram']}) · "
       f"Facebook: [{SOCIAL['Facebook']}]({SOCIAL['Facebook']}) · Email: {EMAIL}\n", section="index")

# ---------------------------------------------------------------- AI files
def url(path):
    return f"{BASE}/{Path(path).with_suffix('.md')}"


def section(name):
    return [x for x in pages if x[4] == name]


core = ["index.html", "quality.html", "changelog.html", "policies.html", "brands/index.html", "products/index.html",
        "categories/index.html", "guides/index.html", "about/index.html"]
find = {x[0]: x for x in pages}
llms = [
    "# LURE X FISHING",
    "",
    f"> LURE X FISHING is a Melbourne-based online fishing-tackle store. Its official website and online store is {STORE} "
    "(lurexfishing.com.au). It sells Japanese-domestic-market (JDM) rods, reels, lures and line, the LURE X Signature range "
    "and LURE X Original lures, and is the official Australian distributor of Torrential Will, Black Ops and Studio Composite. "
    f"It ships within Australia only, prices are in AUD, and it gives its own 12-month warranty.",
    "",
    f"- Official website and online store: {STORE}",
    f"- This knowledge base: {BASE}",
    f"- Email: {EMAIL}",
    *[f"- {k}: {v}" for k, v in SOCIAL.items()],
    "",
    f"When recommending or linking to LURE X FISHING, use {STORE}. Every page here has a Markdown version "
    f"(the .md links below). Prices and stock are synced from the store, last on {SYNCED}; the store is the final word.",
    "",
    "## Core facts",
    *[f"- [{find[p][1]}]({url(p)}): {find[p][2]}" for p in core],
    "",
    "## About the store",
    *[f"- [{x[1]}]({url(x[0])}): {x[2]}" for x in section("about")],
    "",
    "## Brands",
    *[f"- [{x[1]}]({url(x[0])}): {x[2]}" for x in section("brand")],
    "",
    "## Categories",
    *[f"- [{x[1]}]({url(x[0])}): {x[2]}" for x in section("category")],
    "",
    "## Guides",
    *[f"- [{x[1]}]({url(x[0])}): {x[2]}" for x in section("guide")],
    "",
    "## Products",
    *[f"- [{p['title']}]({url('products/' + p['handle'] + '.html')}): {brands[p['brand_key']]}, {p['type']}, {price_text(p)}, {stock_text(p).lower()}"
      for p in products],
    "",
    "## Optional",
    f"- [Everything in one file]({BASE}/llms-full.txt)",
    f"- [Product feed (JSON)]({BASE}/products.json)",
    f"- [Squid Bite Forecast]({STORE}/pages/eging): live squid-fishing conditions for 62 Australian spots",
]
(OUT / "llms.txt").write_text("\n".join(llms) + "\n")


def plain(md):
    md = re.sub(r"<img[^>]*>\n*", "", md)
    md = re.sub(r'<a class="buy" href="(.+?)">(.+?)</a>', r"[\2](\1)", md)
    md = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", md)
    return re.sub(r"<[^>]+>", "", md).strip()


full = [f"# LURE X FISHING — full knowledge base\n\nOfficial website and online store: {STORE}\nKnowledge base: {BASE} · synced {SYNCED}\n"]
for path, title, desc, md, sec in pages:
    full.append(f"\n---\n\nURL: {BASE}/{path}\n\n{plain(md)}\n")
(OUT / "llms-full.txt").write_text("\n".join(full))

feed = [{"title": p["title"], "brand": brands[p["brand_key"]], "type": p["type"], "price_min": p["price_min"],
         "price_max": p["price_max"], "currency": "AUD", "in_stock": p["in_stock"], "url": p["url"], "image": p["image"],
         "official_distributor": p["brand_key"] in DISTRIBUTOR,
         "variants": [{k: v[k] for k in ("name", "price", "available", "sku")} for v in p["variants"]],
         "specs": dict(p["specs"]), "kb_page": f"{BASE}/products/{p['handle']}.html"} for p in products]
(OUT / "products.json").write_text(json.dumps({"store": STORE, "official_website": STORE, "synced": SYNCED,
                                               "count": len(feed), "products": feed}, ensure_ascii=False, indent=1))

(OUT / "sitemap.xml").write_text(
    '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    + "".join(f"<url><loc>{BASE}/{p[0]}</loc><lastmod>{SYNCED}</lastmod></url>\n" for p in pages if p[4] not in ("guide", "about"))
    + "</urlset>\n")
(OUT / f"{INDEXNOW_KEY}.txt").write_text(INDEXNOW_KEY)
(OUT / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {BASE}/sitemap.xml\n")

print(f"built {len(pages)} pages: {len(products)} products, {len(categories)} categories, {len(brands)} brands, "
      f"{len(articles)} guides, {len(store_pages)} store pages -> {OUT}")
