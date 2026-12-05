#!/usr/bin/env python3
"""Regenerate fixtures/sample_meta_export.csv (synthetic, seeded, no real data).

Six creatives over 14 days:
  * Hook Fatigue          - scroll-stop (3s view) rate decays day over day
  * Body Fatigue          - hooks hold, but ThruPlay / click-through decays
  * Auction CPM Inflation - creative metrics flat, CPM climbs
  * Healthy Scaling (x2)  - budget ramps, efficiency holds (one static image)
  * Low-volume test ad    - too little data; the sanitizer filters it out
"""
from __future__ import annotations

import csv
import random
from datetime import date, timedelta
from pathlib import Path

HEADER = [
    "Ad ID", "Ad name", "Day", "Impressions", "Reach", "Amount spent (USD)",
    "Link clicks", "Results", "3-second video plays", "ThruPlays",
]

CREATIVES = [
    # id, name, days, budget0, budget_growth, cpm0, cpm_growth, hook0, hook_growth, hold0, hold_growth, clicks_per_3s_view, ctr_growth, cvr
    ("120210000000000101", "UGC_Testimonial_HookA_v3", 14, 160, 0.00, 11.5, 0.000, 0.38, -0.045, 0.32, 0.000, 0.030, 0.000, 0.065),
    ("120210000000000102", "Founder_Story_Long_v1", 14, 140, 0.00, 12.0, 0.000, 0.33, 0.000, 0.36, -0.040, 0.034, -0.035, 0.060),
    ("120210000000000103", "Product_Demo_30s_v2", 14, 150, 0.00, 10.0, 0.035, 0.31, 0.000, 0.29, 0.000, 0.035, 0.000, 0.070),
    ("120210000000000104", "Unboxing_Reel_v4", 14, 90, 0.07, 11.0, 0.003, 0.36, 0.000, 0.31, 0.000, 0.033, 0.000, 0.068),
    ("120210000000000105", "Static_Offer_20pct_v2", 14, 80, 0.05, 9.0, 0.002, 0.00, 0.000, 0.00, 0.000, 0.0115, 0.000, 0.055),
    ("120210000000000106", "Carousel_Test_Q4_v1", 4, 3, 0.00, 13.0, 0.000, 0.30, 0.000, 0.30, 0.000, 0.030, 0.000, 0.050),
]


def main(out: Path) -> None:
    rng = random.Random(20261101)
    start = date(2026, 11, 1)
    rows = []
    for ad_id, name, n_days, b0, bg, cpm0, cpmg, hook0, hookg, hold0, holdg, ctr_k, ctrg, cvr in CREATIVES:
        for d in range(n_days):
            spend = round(b0 * (1 + bg) ** d * rng.uniform(0.93, 1.07), 2)
            cpm = cpm0 * (1 + cpmg) ** d * rng.uniform(0.95, 1.05)
            impressions = max(1, int(spend / cpm * 1000))
            freq = 1.15 + 0.05 * d + rng.uniform(-0.03, 0.03)
            reach = min(impressions, int(impressions / freq))
            if hook0 > 0:
                hook = hook0 * (1 + hookg) ** d
                v3s = sum(1 for _ in range(impressions) if rng.random() < hook)
                hold = hold0 * (1 + holdg) ** d
                thru = sum(1 for _ in range(v3s) if rng.random() < hold)
                ctr = ctr_k * hook * (1 + ctrg) ** d  # clicks scale with people who watched
            else:
                v3s = thru = 0
                ctr = ctr_k * (1 + ctrg) ** d
            clicks = sum(1 for _ in range(impressions) if rng.random() < ctr)
            results = sum(1 for _ in range(clicks) if rng.random() < cvr)
            rows.append([ad_id, name, (start + timedelta(days=d)).isoformat(), impressions, reach,
                         f"{spend:.2f}", clicks, results, v3s, thru])
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(HEADER)
        w.writerows(rows)


if __name__ == "__main__":
    main(Path(__file__).resolve().parent.parent / "fixtures" / "sample_meta_export.csv")
