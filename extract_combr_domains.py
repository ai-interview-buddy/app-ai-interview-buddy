#!/usr/bin/env python3
"""
Extract .com.br domains from CrUX top lists (global + Brazil-specific).
Outputs a deduplicated, sorted list of top 100k .com.br domains to combr_domains.txt
Domains are sorted by rank (lower rank = more popular).
"""

import csv
import re
from urllib.parse import urlparse
from pathlib import Path

OUTPUT_FILE = "combr_domains.txt"

def clean_domain(origin: str) -> str | None:
    """Extract and validate a .com.br domain from a CrUX origin."""
    try:
        parsed = urlparse(origin.strip())
        hostname = parsed.hostname or origin.strip()
    except Exception:
        hostname = origin.strip()

    hostname = hostname.lower().strip(".")

    if not hostname.endswith(".com.br"):
        return None

    # Basic sanity: only allow valid domain chars
    if re.match(r'^[a-z0-9][a-z0-9.\-]*\.com\.br$', hostname):
        return hostname
    return None


def load_crux_file(filepath: str) -> dict[str, int]:
    """Load a CrUX CSV file and return {domain: rank} for .com.br domains."""
    domains = {}
    with open(filepath, "r") as f:
        reader = csv.DictReader(f)
        for row in reader:
            origin = row.get("origin", "")
            rank = int(row.get("rank", 999999))
            domain = clean_domain(origin)
            if domain:
                # Keep the best (lowest) rank
                if domain not in domains or rank < domains[domain]:
                    domains[domain] = rank
    return domains


def main():
    print("Extracting .com.br domains from CrUX top lists")
    print("=" * 60)

    all_domains: dict[str, int] = {}

    # Load Brazil-specific CrUX list (primary source - most .com.br domains)
    br_file = "/tmp/crux-br.csv"
    print(f"Loading Brazil CrUX list: {br_file}")
    br_domains = load_crux_file(br_file)
    print(f"  Found {len(br_domains):,} .com.br domains")
    all_domains.update(br_domains)

    # Load global CrUX list (supplementary)
    global_file = "/tmp/crux-top.csv"
    print(f"Loading Global CrUX list: {global_file}")
    global_domains = load_crux_file(global_file)
    print(f"  Found {len(global_domains):,} .com.br domains")

    # Merge: keep best rank
    for domain, rank in global_domains.items():
        if domain not in all_domains or rank < all_domains[domain]:
            all_domains[domain] = rank

    print(f"\nTotal unique .com.br domains: {len(all_domains):,}")

    # Sort by rank (lower = more popular), then alphabetically for ties
    sorted_domains = sorted(all_domains.items(), key=lambda x: (x[1], x[0]))

    # Take top 100k
    top_100k = [d[0] for d in sorted_domains[:100_000]]

    print(f"Writing top {len(top_100k):,} domains to {OUTPUT_FILE}")
    Path(OUTPUT_FILE).write_text("\n".join(top_100k) + "\n")
    print(f"Done! {len(top_100k):,} domains saved to {OUTPUT_FILE}")

    # Show some stats
    print(f"\nSample domains (top 20):")
    for i, domain in enumerate(top_100k[:20], 1):
        print(f"  {i:3d}. {domain} (rank: {all_domains[domain]})")


if __name__ == "__main__":
    main()
