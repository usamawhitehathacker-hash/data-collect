#!/usr/bin/env python3
"""
Convert men-collection-products.json to a Shopify-compatible bulk product
import CSV file: men-collection-products-shopify.csv

Reads the JSON output of extract_men_products.py and produces a CSV that can
be imported directly into Shopify Admin > Products > Import.

Run
---
    python3 convert_to_shopify_csv.py
    python3 convert_to_shopify_csv.py path/to/custom-input.json
"""

import csv
import json
import sys
from pathlib import Path

DEFAULT_INPUT = "men-collection-products.json"
OUTPUT_FILE = "men-collection-products-shopify.csv"

# Exact Shopify CSV column order (32 columns)
SHOPIFY_HEADERS = [
    "Handle",
    "Title",
    "Body (HTML)",
    "Vendor",
    "Product Category",
    "Type",
    "Tags",
    "Published",
    "Option1 Name",
    "Option1 Value",
    "Option2 Name",
    "Option2 Value",
    "Option3 Name",
    "Option3 Value",
    "Variant SKU",
    "Variant Grams",
    "Variant Inventory Tracker",
    "Variant Inventory Qty",
    "Variant Inventory Policy",
    "Variant Fulfillment Service",
    "Variant Price",
    "Variant Compare At Price",
    "Variant Requires Shipping",
    "Variant Taxable",
    "Variant Barcode",
    "Image Src",
    "Image Position",
    "Image Alt Text",
    "Gift Card",
    "SEO Title",
    "SEO Description",
    "Status",
]


def clean_body_html(body_html):
    """Clean body HTML: replace None with empty string."""
    if body_html is None:
        return ""
    return str(body_html)


def build_product_row(product, variant, image_src=None, image_position=None, is_first_row=True):
    """Build a full product row (first row for a product)."""
    options = product.get("options", [])

    # Option names (only on first row)
    option1_name = options[0]["name"] if len(options) > 0 else ""
    option2_name = options[1]["name"] if len(options) > 1 else ""
    option3_name = options[2]["name"] if len(options) > 2 else ""

    # Variant option values
    option1_value = variant.get("option1", "") or ""
    option2_value = variant.get("option2", "") or ""
    option3_value = variant.get("option3", "") or ""

    # Tags as comma-separated string
    tags = product.get("tags", [])
    tags_str = ", ".join(tags) if isinstance(tags, list) else str(tags or "")

    # Variant fields
    variant_price = variant.get("price", "") or ""
    variant_compare = variant.get("compare_at_price", "") or ""
    variant_sku = variant.get("sku", "") or ""
    variant_grams = variant.get("grams", "") if variant.get("grams") is not None else ""
    requires_shipping = "TRUE" if variant.get("requires_shipping", True) else "FALSE"

    row = {
        "Handle": product.get("handle", ""),
        "Title": product.get("title", "") if is_first_row else "",
        "Body (HTML)": clean_body_html(product.get("body_html")) if is_first_row else "",
        "Vendor": product.get("vendor", "") if is_first_row else "",
        "Product Category": "",
        "Type": product.get("product_type", "") if is_first_row else "",
        "Tags": tags_str if is_first_row else "",
        "Published": "TRUE" if is_first_row else "",
        "Option1 Name": option1_name if is_first_row else "",
        "Option1 Value": option1_value,
        "Option2 Name": option2_name if is_first_row else "",
        "Option2 Value": option2_value,
        "Option3 Name": option3_name if is_first_row else "",
        "Option3 Value": option3_value,
        "Variant SKU": variant_sku,
        "Variant Grams": variant_grams,
        "Variant Inventory Tracker": "",
        "Variant Inventory Qty": "",
        "Variant Inventory Policy": "deny",
        "Variant Fulfillment Service": "manual",
        "Variant Price": variant_price,
        "Variant Compare At Price": variant_compare,
        "Variant Requires Shipping": requires_shipping,
        "Variant Taxable": "TRUE",
        "Variant Barcode": "",
        "Image Src": image_src or "",
        "Image Position": image_position if image_position is not None else "",
        "Image Alt Text": product.get("title", "") if (is_first_row and image_src) else ("" if not image_src else ""),
        "Gift Card": "FALSE" if is_first_row else "",
        "SEO Title": product.get("title", "") if is_first_row else "",
        "SEO Description": "",
        "Status": "active" if is_first_row else "",
    }
    return row


def build_variant_row(product, variant):
    """Build a variant-only row (subsequent variants after the first)."""
    option1_value = variant.get("option1", "") or ""
    option2_value = variant.get("option2", "") or ""
    option3_value = variant.get("option3", "") or ""

    variant_price = variant.get("price", "") or ""
    variant_compare = variant.get("compare_at_price", "") or ""
    variant_sku = variant.get("sku", "") or ""
    variant_grams = variant.get("grams", "") if variant.get("grams") is not None else ""
    requires_shipping = "TRUE" if variant.get("requires_shipping", True) else "FALSE"

    row = {col: "" for col in SHOPIFY_HEADERS}
    row["Handle"] = product.get("handle", "")
    row["Option1 Value"] = option1_value
    row["Option2 Value"] = option2_value
    row["Option3 Value"] = option3_value
    row["Variant SKU"] = variant_sku
    row["Variant Grams"] = variant_grams
    row["Variant Inventory Tracker"] = ""
    row["Variant Inventory Qty"] = ""
    row["Variant Inventory Policy"] = "deny"
    row["Variant Fulfillment Service"] = "manual"
    row["Variant Price"] = variant_price
    row["Variant Compare At Price"] = variant_compare
    row["Variant Requires Shipping"] = requires_shipping
    row["Variant Taxable"] = "TRUE"
    row["Variant Barcode"] = ""
    return row


def build_image_row(product, image_src, image_position):
    """Build an image-only row (for images beyond variant count)."""
    row = {col: "" for col in SHOPIFY_HEADERS}
    row["Handle"] = product.get("handle", "")
    row["Image Src"] = image_src
    row["Image Position"] = image_position
    row["Image Alt Text"] = product.get("title", "")
    return row


def convert_product_to_rows(product):
    """Convert a single product to one or more CSV rows."""
    variants = product.get("variants", [])
    images = product.get("images", [])

    if not variants:
        # Product with no variants - still produce one row
        variants = [{}]

    rows = []
    num_variants = len(variants)
    num_images = len(images)
    total_rows = max(num_variants, num_images)

    for i in range(total_rows):
        if i == 0:
            # First row: full product + first variant + first image
            image_src = images[0] if num_images > 0 else None
            image_pos = 1 if num_images > 0 else None
            row = build_product_row(product, variants[0], image_src, image_pos, is_first_row=True)
            rows.append(row)
        elif i < num_variants and i < num_images:
            # Both variant and image data for this row
            row = build_variant_row(product, variants[i])
            row["Image Src"] = images[i]
            row["Image Position"] = i + 1
            row["Image Alt Text"] = product.get("title", "")
            rows.append(row)
        elif i < num_variants:
            # Only variant data
            row = build_variant_row(product, variants[i])
            rows.append(row)
        else:
            # Only image data (images beyond variant count)
            row = build_image_row(product, images[i], i + 1)
            rows.append(row)

    return rows


def convert_json_to_csv(input_path, output_path):
    """Read JSON file and write Shopify CSV."""
    input_file = Path(input_path)
    output_file = Path(output_path)

    if not input_file.exists():
        print(f"Error: {input_file} not found.")
        print("Please run extract_men_products.py first to generate the JSON file.")
        sys.exit(1)

    print(f"Reading {input_file}...")
    data = json.loads(input_file.read_text(encoding="utf-8"))
    products = data.get("products", [])
    print(f"Found {len(products)} products.")

    total_rows = 0
    # Write CSV with UTF-8 BOM for Excel/Shopify compatibility
    with open(output_file, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=SHOPIFY_HEADERS, quoting=csv.QUOTE_ALL)
        writer.writeheader()

        for product in products:
            rows = convert_product_to_rows(product)
            for row in rows:
                writer.writerow(row)
                total_rows += 1

    print(f"\nConversion complete!")
    print(f"  Products processed: {len(products)}")
    print(f"  Total CSV rows:     {total_rows}")
    print(f"  Output file:        {output_file.resolve()}")


def main():
    if len(sys.argv) > 1:
        input_path = sys.argv[1]
    else:
        input_path = DEFAULT_INPUT

    convert_json_to_csv(input_path, OUTPUT_FILE)


if __name__ == "__main__":
    main()
