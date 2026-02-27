#!/usr/bin/env python3
"""
Build an enriched .com.br domain list with:
- CrUX rank (popularity bucket)
- Months present (out of last 5 months - consistency signal)
- Best rank seen across all months
- Whether it appears in the global top-1M list

Outputs combr_domains_enriched.csv
"""

import csv
import re
from urllib.parse import urlparse
from pathlib import Path
from collections import defaultdict

OUTPUT_FILE = "combr_domains_enriched.csv"
TARGET = 100_000

MONTHS = ["202509", "202510", "202511", "202512", "202601"]
BR_FILES = [f"/tmp/crux-br-{m}.csv" for m in MONTHS]
GLOBAL_FILE = "/tmp/crux-top.csv"


def clean_domain(origin: str) -> str | None:
    try:
        parsed = urlparse(origin.strip())
        hostname = parsed.hostname or origin.strip()
    except Exception:
        hostname = origin.strip()
    hostname = hostname.lower().strip(".")
    if not hostname.endswith(".com.br"):
        return None
    if re.match(r'^[a-z0-9][a-z0-9.\-]*\.com\.br$', hostname):
        return hostname
    return None


def load_crux(filepath: str) -> dict[str, int]:
    domains = {}
    with open(filepath, "r") as f:
        reader = csv.DictReader(f)
        for row in reader:
            domain = clean_domain(row.get("origin", ""))
            rank = int(row.get("rank", 999999))
            if domain:
                if domain not in domains or rank < domains[domain]:
                    domains[domain] = rank
    return domains


def main():
    print("Building enriched .com.br domain list")
    print("=" * 60)

    # Track per-domain: best rank, months present
    domain_best_rank: dict[str, int] = {}
    domain_months: dict[str, int] = defaultdict(int)
    domain_latest_rank: dict[str, int] = {}

    # Load each month of Brazil CrUX data
    for i, filepath in enumerate(BR_FILES):
        month = MONTHS[i]
        print(f"Loading {month}... ", end="", flush=True)
        data = load_crux(filepath)
        print(f"{len(data):,} .com.br domains")

        for domain, rank in data.items():
            domain_months[domain] += 1
            if domain not in domain_best_rank or rank < domain_best_rank[domain]:
                domain_best_rank[domain] = rank
            # Latest month rank
            domain_latest_rank[domain] = rank

    # Load global list
    print(f"Loading global CrUX... ", end="", flush=True)
    global_data = load_crux(GLOBAL_FILE)
    print(f"{len(global_data):,} .com.br domains")
    global_set = set(global_data.keys())

    # Merge global ranks
    for domain, rank in global_data.items():
        if domain not in domain_best_rank or rank < domain_best_rank[domain]:
            domain_best_rank[domain] = rank
        if domain not in domain_latest_rank:
            domain_latest_rank[domain] = rank

    all_domains = set(domain_best_rank.keys())
    print(f"\nTotal unique .com.br domains: {len(all_domains):,}")

    # Sort: by best rank ASC, then months present DESC, then alpha
    sorted_domains = sorted(
        all_domains,
        key=lambda d: (domain_best_rank[d], -domain_months.get(d, 0), d)
    )

    top = sorted_domains[:TARGET]

    # Write enriched CSV
    print(f"Writing top {len(top):,} domains to {OUTPUT_FILE}")
    with open(OUTPUT_FILE, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow([
            "domain",
            "rank",
            "best_rank",
            "months_in_top_1m",
            "total_months_tracked",
            "in_global_top_1m",
        ])
        for domain in top:
            writer.writerow([
                domain,
                domain_latest_rank.get(domain, ""),
                domain_best_rank[domain],
                domain_months.get(domain, 0),
                len(MONTHS),
                "yes" if domain in global_set else "no",
            ])

    print(f"Done! {len(top):,} domains saved.\n")

    # Stats
    in_global = sum(1 for d in top if d in global_set)
    by_months = defaultdict(int)
    for d in top:
        by_months[domain_months.get(d, 0)] += 1

    print("Stats for top 100k:")
    print(f"  In global top-1M: {in_global:,}")
    print(f"  Months present distribution:")
    for m in sorted(by_months.keys(), reverse=True):
        print(f"    {m}/{len(MONTHS)} months: {by_months[m]:,} domains")

    print(f"\nSample (top 15):")
    with open(OUTPUT_FILE) as f:
        reader = csv.reader(f)
        for i, row in enumerate(reader):
            if i <= 15:
                print(f"  {','.join(row)}")


if __name__ == "__main__":
    main()
