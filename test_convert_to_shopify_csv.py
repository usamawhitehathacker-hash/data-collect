#!/usr/bin/env python3
"""
Tests for convert_to_shopify_csv.py

Run with: python3 -m pytest test_convert_to_shopify_csv.py -v
"""

import csv
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

from convert_to_shopify_csv import (
    SHOPIFY_HEADERS,
    build_image_row,
    build_product_row,
    build_variant_row,
    clean_body_html,
    convert_json_to_csv,
    convert_product_to_rows,
)

# ---------------------------------------------------------------------------
# Sample fixture data
# ---------------------------------------------------------------------------

SAMPLE_PRODUCTS = [
    {
        "id": 1001,
        "handle": "classic-leather-jacket",
        "title": "Classic Leather Jacket",
        "vendor": "The Jacket Maker",
        "product_type": "Leather Jackets",
        "tags": ["leather", "classic", "men"],
        "url": "https://www.thejacketmaker.com/products/classic-leather-jacket",
        "options": [
            {"name": "Size", "position": 1, "values": ["S", "M", "L"]},
            {"name": "Color", "position": 2, "values": ["Black", "Brown"]},
        ],
        "variants": [
            {
                "id": 2001,
                "title": "S / Black",
                "sku": "CLJ-S-BLK",
                "price": "249.99",
                "compare_at_price": "299.99",
                "available": True,
                "option1": "S",
                "option2": "Black",
                "option3": None,
                "grams": 1500,
                "requires_shipping": True,
            },
            {
                "id": 2002,
                "title": "M / Black",
                "sku": "CLJ-M-BLK",
                "price": "249.99",
                "compare_at_price": "299.99",
                "available": True,
                "option1": "M",
                "option2": "Black",
                "option3": None,
                "grams": 1600,
                "requires_shipping": True,
            },
            {
                "id": 2003,
                "title": "L / Brown",
                "sku": "CLJ-L-BRN",
                "price": "259.99",
                "compare_at_price": None,
                "available": False,
                "option1": "L",
                "option2": "Brown",
                "option3": None,
                "grams": 1700,
                "requires_shipping": True,
            },
        ],
        "images": [
            "https://cdn.shopify.com/img1.jpg",
            "https://cdn.shopify.com/img2.jpg",
        ],
        "body_html": "<p>A classic leather jacket for men.</p>",
        "collections": ["mens-leather-jackets"],
    },
    {
        "id": 1002,
        "handle": "suede-bomber",
        "title": "Suede Bomber",
        "vendor": "The Jacket Maker",
        "product_type": "Bomber Jackets",
        "tags": ["suede", "bomber"],
        "url": "https://www.thejacketmaker.com/products/suede-bomber",
        "options": [
            {"name": "Size", "position": 1, "values": ["M", "L"]},
        ],
        "variants": [
            {
                "id": 3001,
                "title": "M",
                "sku": "SB-M",
                "price": "199.99",
                "compare_at_price": None,
                "available": True,
                "option1": "M",
                "option2": None,
                "option3": None,
                "grams": 1200,
                "requires_shipping": True,
            },
        ],
        "images": [
            "https://cdn.shopify.com/suede1.jpg",
            "https://cdn.shopify.com/suede2.jpg",
            "https://cdn.shopify.com/suede3.jpg",
            "https://cdn.shopify.com/suede4.jpg",
        ],
        "body_html": None,
        "collections": ["mens-bomber-jackets", "mens-suede-jackets"],
    },
    {
        "id": 1003,
        "handle": "wool-overcoat",
        "title": "Wool Overcoat",
        "vendor": "The Jacket Maker",
        "product_type": "Coats",
        "tags": ["wool", "overcoat", "winter", "formal"],
        "url": "https://www.thejacketmaker.com/products/wool-overcoat",
        "options": [
            {"name": "Size", "position": 1, "values": ["S", "M"]},
            {"name": "Color", "position": 2, "values": ["Grey", "Navy"]},
            {"name": "Length", "position": 3, "values": ["Regular", "Long"]},
        ],
        "variants": [
            {
                "id": 4001,
                "title": "S / Grey / Regular",
                "sku": "WO-S-GR-R",
                "price": "349.99",
                "compare_at_price": "399.99",
                "available": True,
                "option1": "S",
                "option2": "Grey",
                "option3": "Regular",
                "grams": 2000,
                "requires_shipping": True,
            },
            {
                "id": 4002,
                "title": "M / Navy / Long",
                "sku": "WO-M-NV-L",
                "price": "359.99",
                "compare_at_price": "399.99",
                "available": True,
                "option1": "M",
                "option2": "Navy",
                "option3": "Long",
                "grams": 2200,
                "requires_shipping": False,
            },
        ],
        "images": [
            "https://cdn.shopify.com/wool1.jpg",
        ],
        "body_html": "<h2>Premium Wool</h2><p>Warm &amp; stylish.</p>",
        "collections": ["mens-wool-coats-jackets"],
    },
]


def create_sample_json(tmp_path):
    """Create a sample JSON file matching the extraction script's output format."""
    data = {
        "source": "https://www.thejacketmaker.com",
        "section": "Men",
        "fetched_at": "2024-01-15T10:00:00Z",
        "total_products": len(SAMPLE_PRODUCTS),
        "total_collections": 5,
        "collections_scraped": [
            "mens-leather-jackets",
            "mens-bomber-jackets",
            "mens-suede-jackets",
            "mens-wool-coats-jackets",
        ],
        "products": SAMPLE_PRODUCTS,
    }
    json_file = tmp_path / "test-products.json"
    json_file.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    return json_file


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


class TestShopifyHeaders:
    """Test that CSV has correct header row with all 32 Shopify columns."""

    def test_header_count(self):
        assert len(SHOPIFY_HEADERS) == 32

    def test_header_names(self):
        expected_first = "Handle"
        expected_last = "Status"
        assert SHOPIFY_HEADERS[0] == expected_first
        assert SHOPIFY_HEADERS[-1] == expected_last

    def test_csv_header_row(self, tmp_path):
        json_file = create_sample_json(tmp_path)
        csv_file = tmp_path / "output.csv"
        convert_json_to_csv(str(json_file), str(csv_file))

        with open(csv_file, "r", encoding="utf-8-sig") as f:
            reader = csv.reader(f)
            header = next(reader)

        assert header == SHOPIFY_HEADERS


class TestMultiVariantProduct:
    """Test that a product with 3 variants produces correct multi-row output."""

    def test_three_variants_produce_three_rows(self):
        product = SAMPLE_PRODUCTS[0]  # Classic Leather Jacket: 3 variants, 2 images
        rows = convert_product_to_rows(product)
        assert len(rows) == 3  # max(3 variants, 2 images) = 3

    def test_first_row_has_full_product_info(self):
        product = SAMPLE_PRODUCTS[0]
        rows = convert_product_to_rows(product)
        first = rows[0]

        assert first["Handle"] == "classic-leather-jacket"
        assert first["Title"] == "Classic Leather Jacket"
        assert first["Vendor"] == "The Jacket Maker"
        assert first["Type"] == "Leather Jackets"
        assert first["Published"] == "TRUE"
        assert first["Status"] == "active"
        assert first["Gift Card"] == "FALSE"

    def test_first_row_has_first_variant(self):
        product = SAMPLE_PRODUCTS[0]
        rows = convert_product_to_rows(product)
        first = rows[0]

        assert first["Option1 Name"] == "Size"
        assert first["Option1 Value"] == "S"
        assert first["Option2 Name"] == "Color"
        assert first["Option2 Value"] == "Black"
        assert first["Variant SKU"] == "CLJ-S-BLK"
        assert first["Variant Price"] == "249.99"
        assert first["Variant Compare At Price"] == "299.99"
        assert first["Variant Grams"] == 1500

    def test_first_row_has_first_image(self):
        product = SAMPLE_PRODUCTS[0]
        rows = convert_product_to_rows(product)
        first = rows[0]

        assert first["Image Src"] == "https://cdn.shopify.com/img1.jpg"
        assert first["Image Position"] == 1

    def test_subsequent_rows_have_only_handle_and_variant(self):
        product = SAMPLE_PRODUCTS[0]
        rows = convert_product_to_rows(product)
        second = rows[1]

        assert second["Handle"] == "classic-leather-jacket"
        assert second["Title"] == ""
        assert second["Vendor"] == ""
        assert second["Published"] == ""
        assert second["Status"] == ""
        assert second["Option1 Value"] == "M"
        assert second["Option2 Value"] == "Black"
        assert second["Variant SKU"] == "CLJ-M-BLK"
        assert second["Variant Price"] == "249.99"

    def test_third_row_variant_only(self):
        product = SAMPLE_PRODUCTS[0]
        rows = convert_product_to_rows(product)
        third = rows[2]

        assert third["Handle"] == "classic-leather-jacket"
        assert third["Title"] == ""
        assert third["Option1 Value"] == "L"
        assert third["Option2 Value"] == "Brown"
        assert third["Variant SKU"] == "CLJ-L-BRN"
        assert third["Variant Price"] == "259.99"
        assert third["Variant Compare At Price"] == ""
        # No image for third row (only 2 images)
        assert third["Image Src"] == ""


class TestExtraImages:
    """Test that extra images beyond variant count get their own rows."""

    def test_more_images_than_variants(self):
        product = SAMPLE_PRODUCTS[1]  # Suede Bomber: 1 variant, 4 images
        rows = convert_product_to_rows(product)
        # max(1 variant, 4 images) = 4 rows
        assert len(rows) == 4

    def test_extra_image_rows_have_only_image_data(self):
        product = SAMPLE_PRODUCTS[1]
        rows = convert_product_to_rows(product)

        # Rows 2, 3, 4 should be image-only (indices 1, 2, 3)
        for i in range(1, 4):
            row = rows[i]
            assert row["Handle"] == "suede-bomber"
            assert row["Image Src"] != ""
            assert row["Image Position"] == i + 1
            # Variant fields should be empty on image-only rows
            assert row["Variant SKU"] == ""
            assert row["Variant Price"] == ""

    def test_image_positions_sequential(self):
        product = SAMPLE_PRODUCTS[1]
        rows = convert_product_to_rows(product)

        assert rows[0]["Image Position"] == 1
        assert rows[1]["Image Position"] == 2
        assert rows[2]["Image Position"] == 3
        assert rows[3]["Image Position"] == 4


class TestTags:
    """Test that Tags are comma-separated in a single cell."""

    def test_tags_comma_separated(self):
        product = SAMPLE_PRODUCTS[0]
        rows = convert_product_to_rows(product)
        first = rows[0]
        assert first["Tags"] == "leather, classic, men"

    def test_multiple_tags(self):
        product = SAMPLE_PRODUCTS[2]  # Wool Overcoat: 4 tags
        rows = convert_product_to_rows(product)
        first = rows[0]
        assert first["Tags"] == "wool, overcoat, winter, formal"

    def test_tags_in_csv_file(self, tmp_path):
        json_file = create_sample_json(tmp_path)
        csv_file = tmp_path / "output.csv"
        convert_json_to_csv(str(json_file), str(csv_file))

        with open(csv_file, "r", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            rows = list(reader)

        # First product's tags
        assert rows[0]["Tags"] == "leather, classic, men"


class TestBooleanFields:
    """Test that Published is TRUE, Status is active, Gift Card is FALSE."""

    def test_published_is_true(self):
        product = SAMPLE_PRODUCTS[0]
        rows = convert_product_to_rows(product)
        assert rows[0]["Published"] == "TRUE"

    def test_status_is_active(self):
        product = SAMPLE_PRODUCTS[0]
        rows = convert_product_to_rows(product)
        assert rows[0]["Status"] == "active"

    def test_gift_card_is_false(self):
        product = SAMPLE_PRODUCTS[0]
        rows = convert_product_to_rows(product)
        assert rows[0]["Gift Card"] == "FALSE"

    def test_variant_requires_shipping_true(self):
        product = SAMPLE_PRODUCTS[0]
        rows = convert_product_to_rows(product)
        assert rows[0]["Variant Requires Shipping"] == "TRUE"

    def test_variant_requires_shipping_false(self):
        product = SAMPLE_PRODUCTS[2]  # Wool Overcoat, second variant has requires_shipping=False
        rows = convert_product_to_rows(product)
        assert rows[1]["Variant Requires Shipping"] == "FALSE"

    def test_variant_taxable_true(self):
        product = SAMPLE_PRODUCTS[0]
        rows = convert_product_to_rows(product)
        assert rows[0]["Variant Taxable"] == "TRUE"

    def test_variant_inventory_policy(self):
        product = SAMPLE_PRODUCTS[0]
        rows = convert_product_to_rows(product)
        assert rows[0]["Variant Inventory Policy"] == "deny"

    def test_variant_fulfillment_service(self):
        product = SAMPLE_PRODUCTS[0]
        rows = convert_product_to_rows(product)
        assert rows[0]["Variant Fulfillment Service"] == "manual"


class TestNullBodyHtml:
    """Test that a product with null body_html produces empty string in CSV."""

    def test_null_body_html_becomes_empty(self):
        product = SAMPLE_PRODUCTS[1]  # Suede Bomber has body_html: None
        rows = convert_product_to_rows(product)
        assert rows[0]["Body (HTML)"] == ""

    def test_clean_body_html_none(self):
        assert clean_body_html(None) == ""

    def test_clean_body_html_string(self):
        assert clean_body_html("<p>Hello</p>") == "<p>Hello</p>"

    def test_null_body_in_csv(self, tmp_path):
        json_file = create_sample_json(tmp_path)
        csv_file = tmp_path / "output.csv"
        convert_json_to_csv(str(json_file), str(csv_file))

        with open(csv_file, "r", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            rows = list(reader)

        # Second product (Suede Bomber) starts at row index 3 (after 3 rows for first product)
        # First product: 3 rows, second product starts at index 3
        suede_row = rows[3]
        assert suede_row["Body (HTML)"] == ""


class TestMissingJsonFile:
    """Test the script handles missing JSON file gracefully."""

    def test_missing_file_exits_with_code_1(self):
        result = subprocess.run(
            [sys.executable, "convert_to_shopify_csv.py", "nonexistent-file.json"],
            capture_output=True,
            text=True,
            cwd=str(Path(__file__).parent),
        )
        assert result.returncode == 1
        assert "not found" in result.stdout.lower() or "not found" in result.stderr.lower()

    def test_missing_file_prints_helpful_message(self):
        result = subprocess.run(
            [sys.executable, "convert_to_shopify_csv.py", "nonexistent-file.json"],
            capture_output=True,
            text=True,
            cwd=str(Path(__file__).parent),
        )
        assert "extract_men_products.py" in result.stdout or "extract_men_products.py" in result.stderr


class TestCsvEncoding:
    """Test that the CSV file starts with UTF-8 BOM."""

    def test_utf8_bom(self, tmp_path):
        json_file = create_sample_json(tmp_path)
        csv_file = tmp_path / "output.csv"
        convert_json_to_csv(str(json_file), str(csv_file))

        raw_bytes = csv_file.read_bytes()
        # UTF-8 BOM: EF BB BF
        assert raw_bytes[:3] == b"\xef\xbb\xbf"


class TestThreeOptionProduct:
    """Test product with 3 options (Size, Color, Length)."""

    def test_three_options_on_first_row(self):
        product = SAMPLE_PRODUCTS[2]  # Wool Overcoat: 3 options
        rows = convert_product_to_rows(product)
        first = rows[0]

        assert first["Option1 Name"] == "Size"
        assert first["Option1 Value"] == "S"
        assert first["Option2 Name"] == "Color"
        assert first["Option2 Value"] == "Grey"
        assert first["Option3 Name"] == "Length"
        assert first["Option3 Value"] == "Regular"

    def test_second_variant_options(self):
        product = SAMPLE_PRODUCTS[2]
        rows = convert_product_to_rows(product)
        second = rows[1]

        assert second["Option1 Value"] == "M"
        assert second["Option2 Value"] == "Navy"
        assert second["Option3 Value"] == "Long"


class TestEndToEndCsv:
    """Integration test: full JSON to CSV conversion."""

    def test_full_conversion(self, tmp_path):
        json_file = create_sample_json(tmp_path)
        csv_file = tmp_path / "output.csv"
        convert_json_to_csv(str(json_file), str(csv_file))

        assert csv_file.exists()

        with open(csv_file, "r", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            rows = list(reader)

        # Product 1: 3 variants, 2 images -> max(3, 2) = 3 rows
        # Product 2: 1 variant, 4 images -> max(1, 4) = 4 rows
        # Product 3: 2 variants, 1 image -> max(2, 1) = 2 rows
        # Total: 3 + 4 + 2 = 9 rows
        assert len(rows) == 9

    def test_csv_is_valid(self, tmp_path):
        json_file = create_sample_json(tmp_path)
        csv_file = tmp_path / "output.csv"
        convert_json_to_csv(str(json_file), str(csv_file))

        with open(csv_file, "r", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            for row in reader:
                # Every row should have exactly 32 fields
                assert len(row) == 32
