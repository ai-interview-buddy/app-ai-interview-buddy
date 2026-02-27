#!/usr/bin/env python3
"""
Fetch .com.br domains from Certificate Transparency logs via crt.sh
Outputs a deduplicated list of domains to combr_domains.txt

Usage:
    python fetch_combr_domains.py

Requirements:
    pip install requests
"""

import requests
import time
import json
import re
from pathlib import Path

OUTPUT_FILE = "combr_domains.txt"
BATCH_SIZE = 1000  # crt.sh returns up to 1000 per query
REQUEST_DELAY = 2  # seconds between requests to be polite

# crt.sh supports pagination via "after" parameter (cert ID)

BASE_URL = "https://crt.sh/"


def clean_domain(name: str) -> str | None:
    """Normalize and validate a domain name."""
    name = name.strip().lower().lstrip("*.")
    # Must end with .com.br
    if not name.endswith(".com.br"):
        return None
    # Basic sanity check
    if re.match(r'^[a-z0-9]*.com.br$', name):
        return name
    return None


def fetch_page(after_id: int = 0) -> tuple[list[str], int]:
    """
    Fetch a page of .com.br cert entries from crt.sh.
    Returns (list of domains, last cert ID seen).
    """
    params = {
        "q": "%.com.br",
        "output": "json",
    }
    if after_id:
        params["after"] = after_id

    try:
        resp = requests.get(BASE_URL, params=params, timeout=30)
        resp.raise_for_status()
        data = resp.json()
    except requests.exceptions.RequestException as e:
        print(f"  Request error: {e}")
        return [], after_id
    except json.JSONDecodeError:
        print("  Failed to parse JSON response")
        return [], after_id

    domains = []
    last_id = after_id

    for entry in data:
        cert_id = entry.get("id", 0)
        if cert_id > last_id:
            last_id = cert_id

        # name_value can contain multiple domains separated by newlines
        name_value = entry.get("name_value", "")
        for raw in name_value.split("\n"):
            domain = clean_domain(raw)
            if domain:
                domains.append(domain)

    return domains, last_id


def main():
    print("Fetching .com.br domains from crt.sh Certificate Transparency logs")
    print("=" * 60)

    all_domains: set[str] = set()
    after_id = 0
    page = 1
    no_new_results = 0

    while True:
        print(f"Page {page:4d} | after_id={after_id:10d} | unique domains so far: {len(all_domains):,}")

        domains, new_after_id = fetch_page(after_id)

        if not domains and new_after_id == after_id:
            no_new_results += 1
            if no_new_results >= 3:
                print("No new results after 3 attempts. Done.")
                break
            print(f"  Empty page, retrying in {REQUEST_DELAY * 2}s...")
            time.sleep(REQUEST_DELAY * 2)
            continue

        no_new_results = 0
        before = len(all_domains)
        all_domains.update(domains)
        new_count = len(all_domains) - before
        print(f"          | +{new_count:5d} new domains this page")

        after_id = new_after_id
        page += 1

        # Save progress every 10 pages
        if page % 10 == 0:
            save_domains(all_domains)
            print(f"  >>> Progress saved: {len(all_domains):,} domains")

        time.sleep(REQUEST_DELAY)

        # Stop condition - adjust as needed
        if len(all_domains) >= 100_000:
            print(f"\nReached 100k domains target!")
            break

    save_domains(all_domains)
    print(f"\nDone! {len(all_domains):,} unique .com.br domains saved to {OUTPUT_FILE}")


def save_domains(domains: set[str]):
    sorted_domains = sorted(domains)
    Path(OUTPUT_FILE).write_text("\n".join(sorted_domains) + "\n")


if __name__ == "__main__":
    main()
