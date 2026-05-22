# thejacketmaker.com — Men Collection Data Extractor

Extract **all products from every Men sub-collection** of `thejacketmaker.com`
into a single JSON file.

## What you get

A file named **`men-collection-products.json`** containing:

```jsonc
{
  "source": "https://www.thejacketmaker.com",
  "section": "Men",
  "fetched_at": "2026-05-22T...",
  "total_products": 350,            // example
  "total_collections": 47,
  "collections_scraped": ["mens-leather-jackets", "mens-bomber-jackets", ...],
  "products": [
    {
      "id": 8385321173279,
      "handle": "ionic-black-leather-jacket",
      "title": "Ionic Black Leather Jacket",
      "vendor": "The Jacket Maker",
      "product_type": "Leather Jacket",
      "tags": [...],
      "url": "https://www.thejacketmaker.com/products/ionic-black-leather-jacket",
      "min_price": 290.0,
      "max_price": 340.0,
      "currency": "USD",
      "options": [{"name": "Size", "values": ["XS","S","M","L","XL","XXL"]}, ...],
      "variants": [
        {"id": ..., "title": "S", "sku": "TJM-...", "price": "290.00",
         "compare_at_price": null, "available": true, ...}
      ],
      "images": ["https://www.thejacketmaker.com/cdn/shop/...jpg", ...],
      "featured_image": "https://www.thejacketmaker.com/cdn/shop/...jpg",
      "body_html": "<p>Description...</p>",
      "collections": ["mens-leather-jackets", "mens-best-sellers"]
    },
    ...
  ]
}
```

## How to run (local computer)

> Yeh script local pc / VPS pe chalein — sandbox pe site bot-block kar deti hai.

```bash
# Recommended (handles bot-protection automatically)
pip install cloudscraper

# OR just:
pip install requests

python3 extract_men_products.py
```

The script will print progress for every collection and finally save
`men-collection-products.json` in the current directory.

## Notes

- The script uses Shopify's public endpoint
  `https://www.thejacketmaker.com/collections/{handle}/products.json` (paginated).
- Products that appear in multiple Men sub-collections are stored **once** with
  a `collections: [...]` array listing every collection they belong to.
- Be polite — there's already a small delay between page requests.
- If you hit `403 Forbidden`, install `cloudscraper` (it solves Shopify's bot
  challenge) and re-run.
