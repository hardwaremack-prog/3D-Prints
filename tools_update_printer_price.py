"""Refreshes printer.json with the current A1 mini prices. Runs daily from .github/workflows/printer-price.yml.

Bambu's store page carries the prices as schema.org JSON-LD (ProductGroup -> hasVariant -> offers.price).
Micro Center (refurbished) often blocks automated requests; when it does, its price stays as it was and
only the link is shown. A price is only replaced when a fresh one was actually read.
"""
import json, re, sys, datetime, urllib.request

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
LD = re.compile(r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>', re.S)

def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html", "Accept-Language": "en-US"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "replace")

def offers_from_html(html):
    """Yield (name, price, currency, in_stock) for every Offer found in the page's JSON-LD."""
    for block in LD.findall(html):
        try: data = json.loads(block)
        except ValueError: continue
        for node in (data if isinstance(data, list) else [data]):
            for prod in node.get("hasVariant", [node]):
                off = prod.get("offers") or {}
                for o in (off if isinstance(off, list) else [off]):
                    p = o.get("price", o.get("lowPrice"))
                    if p is None: continue
                    yield prod.get("name", ""), float(p), o.get("priceCurrency", "USD"), "InStock" in str(o.get("availability", "InStock"))

def main(path="printer.json"):
    d = json.load(open(path))
    today = datetime.date.today().isoformat()
    changed = False
    pages = {}
    for opt in d["options"]:
        src = opt.get("source")
        if not src: continue
        try:
            if src not in pages: pages[src] = list(offers_from_html(get(src)))
        except Exception as e:
            print(f"  {opt['label']}: could not read {src} ({e.__class__.__name__}); keeping last price"); pages[src] = []
        match = [o for o in pages[src] if re.search(opt["match"], o[0], re.I)] if opt.get("match") else pages[src][:1]
        if not match:
            print(f"  {opt['label']}: no price found; keeping last price"); continue
        name, price, cur, stock = match[0]
        price = int(price) if price == int(price) else round(price, 2)
        if (opt.get("price"), opt.get("in_stock")) != (price, stock): changed = True
        opt.update(price=price, currency=cur, in_stock=stock, checked=today)
        print(f"  {opt['label']}: {cur} {price} ({'in stock' if stock else 'out of stock'})")
    d["checked"] = today
    json.dump(d, open(path, "w"), indent=2)
    return changed

if __name__ == "__main__":
    main(*sys.argv[1:])
