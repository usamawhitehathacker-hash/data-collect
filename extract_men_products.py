#!/usr/bin/env python3
"""
Extract ALL Men's collection products from thejacketmaker.com (Shopify)
into a single JSON file: men-collection-products.json

How it works
------------
1. For every Men sub-collection handle, hit the public Shopify endpoint:
       https://www.thejacketmaker.com/collections/{handle}/products.json
   (paginated with ?page=1,2,...)
2. Normalize and de-duplicate products by id.
3. Track which collections each product appears in.
4. Save one combined JSON file.

Run
---
    pip install requests          # or:  pip install cloudscraper
    python3 extract_men_products.py
"""

import json
import time
from pathlib import Path

# ---------------- HTTP client with bot-protection fallback ----------------
# Try cloudscraper (handles Cloudflare/Shopify bot challenges) first; if not
# installed, fall back to requests; if neither is installed, fall back to
# urllib (works on networks that aren't bot-blocked).

_session = None
_get = None
try:
    import cloudscraper  # type: ignore
    _session = cloudscraper.create_scraper(browser={"browser": "chrome", "platform": "windows", "mobile": False})
    def _get(url, timeout=30):
        return _session.get(url, timeout=timeout)
    print("[http] using cloudscraper")
except Exception:
    try:
        import requests  # type: ignore
        _session = requests.Session()
        _session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
            "Accept": "application/json,text/plain,*/*",
            "Accept-Language": "en-US,en;q=0.9",
        })
        def _get(url, timeout=30):
            return _session.get(url, timeout=timeout)
        print("[http] using requests")
    except Exception:
        import urllib.request
        def _get(url, timeout=30):
            req = urllib.request.Request(url, headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
                "Accept": "application/json,text/plain,*/*",
            })
            class _Resp:
                def __init__(self, raw):
                    self.status_code = raw.status
                    self._raw = raw.read()
                @property
                def text(self):
                    return self._raw.decode("utf-8", errors="replace")
                def json(self):
                    return json.loads(self.text)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return _Resp(r)
        print("[http] using urllib (install 'cloudscraper' for best results)")


BASE_URL = "https://www.thejacketmaker.com"
OUTPUT_FILE = "men-collection-products.json"

# All Men sub-collection handles, scraped from /pages/men-jackets navigation.
MEN_COLLECTION_HANDLES = [
    # Leather Jackets
    "mens-leather-jackets",
    "mens-bomber-jackets",
    "mens-biker-leather-jackets",
    "mens-suede-jackets",
    "mens-varsity-jacket",
    "mens-leather-vests",
    "mens-blazers",
    "mens-fur-shearling-jackets",
    "mens-aviator-jackets",
    "mens-leather-puffer-jackets",
    "mens-leather-jackets-hood",
    "mens-best-sellers",
    "clearance-sale",
    "factory-seconds",
    "mens-winter-jackets",
    # Tech & Fabric Jackets
    "mens-windbreaker-jackets",
    "mens-summer-jackets",
    "mens-denim-jackets",
    "mens-waxed-canvas-jackets",
    "mens-puffer-vests",
    "mens-puffer-jackets",
    "mens-lightweight-jackets",
    "mens-soft-shell-jackets",
    # Coats
    "mens-winter-coats",
    "mens-leather-coats",
    "mens-wool-coats-jackets",
    "mens-fur-shearling-coats",
    "mens-leather-dusters",
    "mens-trench-coats",
    # Shoes
    "mens-leather-shoes",
    "mens-leather-loafers",
    "mens-dress-shoes",
    "mens-casual-shoes",
    "mens-leather-boots",
    "mens-leather-sneakers",
    # Bags
    "leather-bags",
    "vintage-leather-bags",
    "laptop-leather-bags",
    "leather-travel-bags",
    "leather-business-bags",
    "leather-backpacks",
    "sale",
    # Leather Accessories
    "leather-gifts",
    "leather-wallets",
    "mens-leather-belts",
    # Gifts
    "gift-set",
    "gifts-for-him",
]


def http_get_json(url, retries=3, sleep=2):
    last = None
    for i in range(1, retries + 1):
        try:
            r = _get(url, timeout=30)
            if getattr(r, "status_code", 200) != 200:
                raise RuntimeError(f"HTTP {r.status_code}")
            return r.json()
        except Exception as e:
            last = e
            print(f"  [retry {i}/{retries}] {url} -> {e}")
            time.sleep(sleep * i)
    raise RuntimeError(f"Failed: {url} ({last})")


def fetch_collection_products(handle, page_size=250):
    """Paginate /collections/{handle}/products.json until empty."""
    products, page = [], 1
    while True:
        url = f"{BASE_URL}/collections/{handle}/products.json?limit={page_size}&page={page}"
        try:
            data = http_get_json(url)
        except Exception as e:
            print(f"  ! Skipping {handle} page {page}: {e}")
            break
        batch = data.get("products", [])
        if not batch:
            break
        products.extend(batch)
        print(f"  - {handle} page {page}: +{len(batch)} (total {len(products)})")
        if len(batch) < page_size:
            break
        page += 1
        time.sleep(0.4)
    return products


def normalize_product(p, collection_handle):
    images = [img.get("src") for img in p.get("images", []) if img.get("src")]
    variants = [
        {
            "id": v.get("id"),
            "title": v.get("title"),
            "sku": v.get("sku"),
            "price": v.get("price"),
            "compare_at_price": v.get("compare_at_price"),
            "available": v.get("available"),
            "option1": v.get("option1"),
            "option2": v.get("option2"),
            "option3": v.get("option3"),
            "grams": v.get("grams"),
            "requires_shipping": v.get("requires_shipping"),
        }
        for v in p.get("variants", [])
    ]
    options = [
        {"name": o.get("name"), "position": o.get("position"), "values": o.get("values")}
        for o in p.get("options", [])
    ]
    prices = [float(v["price"]) for v in p.get("variants", []) if v.get("price")]
    return {
        "id": p.get("id"),
        "handle": p.get("handle"),
        "title": p.get("title"),
        "vendor": p.get("vendor"),
        "product_type": p.get("product_type"),
        "tags": p.get("tags", []),
        "url": f"{BASE_URL}/products/{p.get('handle')}",
        "published_at": p.get("published_at"),
        "created_at": p.get("created_at"),
        "updated_at": p.get("updated_at"),
        "min_price": min(prices) if prices else None,
        "max_price": max(prices) if prices else None,
        "currency": "USD",
        "options": options,
        "variants": variants,
        "images": images,
        "featured_image": images[0] if images else None,
        "body_html": p.get("body_html"),
        "collections": [collection_handle],
    }


def main():
    products_by_id, seen = {}, []
    for idx, handle in enumerate(MEN_COLLECTION_HANDLES, 1):
        print(f"\n[{idx}/{len(MEN_COLLECTION_HANDLES)}] Collection: {handle}")
        try:
            raw = fetch_collection_products(handle)
        except Exception as e:
            print(f"  ! Failed {handle}: {e}")
            continue
        if not raw:
            print("  (no products / not found)")
            continue
        seen.append(handle)
        for p in raw:
            pid = p.get("id")
            if pid in products_by_id:
                if handle not in products_by_id[pid]["collections"]:
                    products_by_id[pid]["collections"].append(handle)
            else:
                products_by_id[pid] = normalize_product(p, handle)

    products = sorted(products_by_id.values(), key=lambda x: (x.get("title") or "").lower())
    out = {
        "source": BASE_URL,
        "section": "Men",
        "fetched_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "total_products": len(products),
        "total_collections": len(seen),
        "collections_scraped": seen,
        "products": products,
    }
    Path(OUTPUT_FILE).write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print("\n" + "=" * 60)
    print(f"DONE -> {Path(OUTPUT_FILE).resolve()}")
    print(f"Collections scraped : {len(seen)}")
    print(f"Unique products     : {len(products)}")
    print(f"File size           : {Path(OUTPUT_FILE).stat().st_size/1024:.1f} KB")
    print("=" * 60)


if __name__ == "__main__":
    main()
