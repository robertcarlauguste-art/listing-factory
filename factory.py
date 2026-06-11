"""
LISTING FACTORY — Main Orchestrator
Rovanastudio | Chief of Staff System
"""

import json
import os
import sys
import argparse
import base64
import requests
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

SAM_OUTPUT_PATH = "../chief-of-staff/sam_output.json"
FACTORY_LOG = "factory_log.json"


def load_sam_output():
    if os.path.exists(SAM_OUTPUT_PATH):
        with open(SAM_OUTPUT_PATH, "r") as f:
            return json.load(f)
    return None


def log_result(design_id, niche, results):
    log = []
    if os.path.exists(FACTORY_LOG):
        with open(FACTORY_LOG, "r") as f:
            log = json.load(f)
    log.append({
        "timestamp": datetime.now().isoformat(),
        "design_id": design_id,
        "niche": niche,
        "results": results
    })
    with open(FACTORY_LOG, "w") as f:
        json.dump(log, f, indent=2)


def print_header(title):
    print("\n" + "=" * 60)
    print(f"  {title}")
    print("=" * 60)


def print_phase(number, name, status="running"):
    icons = {"running": "⚙️ ", "done": "✅", "skip": "⏭️ ", "error": "❌"}
    icon = icons.get(status, "⚙️ ")
    print(f"\n{icon} Phase {number}: {name}")
    print("-" * 40)


def phase_produce(design, image_path):
    print_phase(3, "PRODUCE — Printify Product Creation")

    api_key = os.getenv("PRINTIFY_API_KEY")
    shop_id = os.getenv("PRINTIFY_SHOP_ID")
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }

    if not image_path or not os.path.exists(image_path):
        print("  No image found. Skipping produce phase.")
        return {"status": "skipped", "product_id": None}

    print("  Uploading image to Printify...")
    with open(image_path, "rb") as f:
        image_data = base64.b64encode(f.read()).decode("utf-8")

    upload_response = requests.post(
        "https://api.printify.com/v1/uploads/images.json",
        headers=headers,
        json={
            "file_name": os.path.basename(image_path),
            "contents": image_data
        }
    )

    if upload_response.status_code not in [200, 201]:
        print(f"  Image upload failed: {upload_response.text}")
        return {"status": "error", "product_id": None}

    image_id = upload_response.json()["id"]
    print(f"  Image uploaded. ID: {image_id}")

    print("  Creating Printify product...")
    title = design.get("etsy_title", "Rovanastudio Design")

    variant_ids = [12126, 12125, 12124, 12127, 12102, 12101, 12100, 12103]

    product_data = {
        "title": title[:140],
        "description": "High quality print-on-demand t-shirt by Rovanastudio.",
        "blueprint_id": 6,
        "print_provider_id": 99,
        "variants": [
            {"id": 12126, "price": 2999, "is_enabled": True},
            {"id": 12125, "price": 2999, "is_enabled": True},
            {"id": 12124, "price": 2999, "is_enabled": True},
            {"id": 12127, "price": 2999, "is_enabled": True},
            {"id": 12102, "price": 2999, "is_enabled": True},
            {"id": 12101, "price": 2999, "is_enabled": True},
            {"id": 12100, "price": 2999, "is_enabled": True},
            {"id": 12103, "price": 2999, "is_enabled": True}
        ],
        "print_areas": [
            {
                "variant_ids": variant_ids,
                "placeholders": [
                    {
                        "position": "front",
                        "images": [
                            {
                                "id": image_id,
                                "x": 0.5,
                                "y": 0.5,
                                "scale": 1.0,
                                "angle": 0,
                                "flipX": False,
                                "flipY": False
                            }
                        ],
                        "decoration_method": "dtg"
                    }
                ]
            }
        ]
    }

    create_response = requests.post(
        f"https://api.printify.com/v1/shops/{shop_id}/products.json",
        headers=headers,
        json=product_data
    )

    if create_response.status_code not in [200, 201]:
        print(f"  Product creation failed: {create_response.text}")
        return {"status": "error", "product_id": None}

    product_id = create_response.json()["id"]
    print(f"  Printify product created. ID: {product_id}")
    return {"status": "success", "product_id": product_id, "image_id": image_id}


def phase_list(design, product_id):
    print_phase(4, "LIST — Etsy Draft Listing")

    if not product_id:
        print("  No Printify product ID. Skipping list phase.")
        return {"status": "skipped"}

    api_key = os.getenv("ETSY_API_KEY")
    shop_id = os.getenv("ETSY_SHOP_ID")
    title = design.get("etsy_title", "Rovanastudio T-Shirt")
    tags = design.get("tags", [])
    niche = design.get("niche", "")

    description = (
        "✨ " + title + "\n\n"
        "Perfect gift for anyone who loves " + niche.lower() + ".\n\n"
        "Premium quality print-on-demand\n"
        "Soft, comfortable unisex fit\n"
        "Ships within 3-5 business days\n\n"
        "Made with love by Rovanastudio"
    )

    listing_data = {
        "quantity": 999,
        "title": title[:140],
        "description": description,
        "price": 29.99,
        "who_made": "i_did",
        "when_made": "made_to_order",
        "taxonomy_id": 213,
        "tags": tags[:13],
        "state": "draft",
        "type": "physical"
    }

    etsy_headers = {"x-api-key": api_key}
    response = requests.post(
        f"https://openapi.etsy.com/v3/application/shops/{shop_id}/listings",
        headers=etsy_headers,
        json=listing_data
    )

    if response.status_code not in [200, 201]:
        print(f"  Etsy listing failed: {response.text}")
        return {"status": "error"}

    listing_id = response.json().get("listing_id")
    print(f"  Etsy draft listing created. ID: {listing_id}")
    return {"status": "success", "listing_id": listing_id}


def run_factory(design, skip_artwork=False, image_path=None):
    print_header("PROCESSING: " + design.get("niche", "Unknown").upper())
    results = {}

    if skip_artwork and image_path:
        print_phase(2, "ARTWORK", "skip")
        print(f"  Using existing image: {image_path}")
        artwork_result = {"status": "manual", "image_path": image_path}
    else:
        print_phase(2, "ARTWORK")
        print("  Auto Gemini generation coming soon.")
        print("  Use --skip-artwork --image <path> to use existing image.")
        artwork_result = {"status": "skipped", "image_path": None}

    results["artwork"] = artwork_result
    final_image_path = artwork_result.get("image_path")

    produce_result = phase_produce(design, final_image_path)
    results["produce"] = produce_result

    list_result = phase_list(design, produce_result.get("product_id"))
    results["list"] = list_result

    log_result(design.get("id"), design.get("niche"), results)

    print_header("FACTORY RUN COMPLETE")
    print(f"  Artwork:  {artwork_result['status']}")
    print(f"  Produce:  {produce_result['status']}")
    print(f"  List:     {list_result['status']}")
    print(f"\n  Logged to {FACTORY_LOG}\n")
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Rovanastudio Listing Factory")
    parser.add_argument("--manual", action="store_true")
    parser.add_argument("--skip-artwork", action="store_true")
    parser.add_argument("--image", type=str)
    parser.add_argument("--design-id", type=int, default=1)
    args = parser.parse_args()

    print_header("ROVANASTUDIO LISTING FACTORY")
    print("  Powered by Chief of Staff | Agent Pipeline")

    if args.manual:
        print("\nMANUAL MODE\n")
        niche = input("Enter niche: ").strip()
        prompt = input("Enter Gemini image prompt (press Enter to skip): ").strip()
        title = input("Enter Etsy title: ").strip()
        tags_input = input("Enter tags (comma separated, max 13): ").strip()
        tags = [t.strip() for t in tags_input.split(",")][:13]
        design = {
            "id": 99,
            "niche": niche,
            "gemini_prompt": prompt,
            "etsy_title": title,
            "tags": tags
        }
        run_factory(design, skip_artwork=args.skip_artwork, image_path=args.image)
    else:
        print("\nAUTO MODE — Reading Sam's output...\n")
        sam_data = load_sam_output()
        if not sam_data:
            print("No sam_output.json found.")
            sys.exit(1)
        designs = sam_data.get("designs", [])
        design = designs[args.design_id - 1]
        print(f"Running Design #{design['id']}: {design['niche']}")
        run_factory(design, skip_artwork=args.skip_artwork, image_path=args.image)
