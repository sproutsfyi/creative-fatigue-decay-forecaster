#!/usr/bin/env python3
"""Local sanitizer for Meta Ads CSV exports.

Runs entirely on your machine. It:
  1. Rejects prompt-injection markers ({{ }}, eval(, exec(, ...) in any cell.
  2. Rejects spreadsheet formula injection (cells starting with = + - @).
  3. Validates logical bounds (clicks <= impressions, reach <= impressions, ...).
  4. Replaces Ad ID + Ad name with creative_<10-char SHA-256> so your naming
     conventions never leave your machine.
  5. Drops creatives with < 5 active days or < 1,000 total impressions.

Output is a JSON payload ready for the `forecast_creative_decay` MCP tool.

Exit codes: 0 = success, 1 = rejected/invalid input.

Usage:
    python scripts/sanitize.py export.csv --target-cpa 45 [-o payload.json]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
from pathlib import Path

import pandas as pd

MIN_ACTIVE_DAYS = 5
MIN_IMPRESSIONS = 1000
MAX_FILE_BYTES = 25 * 1024 * 1024
MAX_ROWS = 20_000

# Canonical column -> accepted header spellings (case/space-insensitive).
COLUMNS: dict[str, list[str]] = {
    "ad_id": ["ad id", "ad_id"],
    "ad_name": ["ad name", "ad_name"],
    "date": ["day", "date", "reporting starts", "reporting_starts"],
    "impressions": ["impressions"],
    "reach": ["reach"],
    "spend": ["amount spent (usd)", "amount spent", "spend", "amount_spent"],
    "clicks": ["link clicks", "clicks", "link_clicks", "clicks (all)"],
    "conversions": ["results", "conversions", "purchases"],
    "video_3s_views": ["3-second video plays", "3-second video views", "video_3s_views", "video plays at 3s"],
    "thruplays": ["thruplays", "thruplay", "thru_plays"],
}
REQUIRED = list(COLUMNS)
INT_COLS = ["impressions", "reach", "clicks", "video_3s_views", "thruplays"]
FLOAT_COLS = ["spend", "conversions"]

INJECTION_PATTERNS = [
    re.compile(p, re.IGNORECASE)
    for p in [
        r"\{\{", r"\}\}", r"\{%", r"\$\{",
        r"\beval\s*\(", r"\bexec\s*\(", r"__import__", r"\bimport\s+os\b", r"\bsubprocess\b",
        r"<\s*script", r"javascript:",
        r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions",
        r"disregard\s+(all\s+)?(previous|prior|above)",
        r"</?\s*(system|assistant|user)\s*>",
        r"\[/?INST\]",
    ]
]
FORMULA_RE = re.compile(r"^[=+\-@]")
CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


class SanitizeError(ValueError):
    """Input rejected. Message is safe to show to the user."""


def _norm(h: str) -> str:
    return re.sub(r"\s+", " ", str(h).replace("﻿", "")).strip().lower()


def creative_hash(ad_id: str, ad_name: str) -> str:
    digest = hashlib.sha256(f"{ad_id.strip()}{ad_name.strip()}".encode("utf-8")).hexdigest()
    return f"creative_{digest[:10]}"


def check_cell(value: str, where: str) -> None:
    if value is None:
        return
    s = str(value)
    if CONTROL_RE.search(s):
        raise SanitizeError(f"Control characters found in {where}.")
    stripped = s.lstrip()
    if FORMULA_RE.match(stripped) or (s and s[0] in "\t\r"):
        raise SanitizeError(f"Spreadsheet formula injection detected in {where} (cell starts with = + - @).")
    for pat in INJECTION_PATTERNS:
        if pat.search(s):
            raise SanitizeError(f"Prompt-injection marker detected in {where}.")


def _map_columns(headers: list[str]) -> dict[str, str]:
    normalized = {_norm(h): h for h in headers}
    mapping, missing = {}, []
    for canon, aliases in COLUMNS.items():
        found = next((normalized[a] for a in aliases if a in normalized), None)
        if found is None:
            missing.append(canon)
        else:
            mapping[canon] = found
    if missing:
        raise SanitizeError("Missing required column(s): " + ", ".join(missing) + ". See README 'Required CSV columns'.")
    return mapping


def _to_number(raw: str, col: str, row_no: int, integer: bool) -> float:
    s = str(raw).strip().replace(",", "").replace("$", "")
    if s in ("", "nan", "-"):
        return 0
    try:
        val = float(s)
    except ValueError:
        raise SanitizeError(f"Row {row_no}: '{col}' is not a number.") from None
    if not math.isfinite(val) or val < 0:
        raise SanitizeError(f"Row {row_no}: '{col}' must be a non-negative number.")
    if integer:
        if val != int(val):
            raise SanitizeError(f"Row {row_no}: '{col}' must be a whole number.")
        return int(val)
    return round(val, 4)


def sanitize_frame(df: pd.DataFrame) -> tuple[list[dict], list[str]]:
    """Validate and anonymize. Returns (rows, dropped_creative_ids)."""
    for h in df.columns:
        check_cell(h, "a column header")
    mapping = _map_columns(list(df.columns))
    if len(df) == 0:
        raise SanitizeError("The CSV has no data rows.")
    if len(df) > MAX_ROWS:
        raise SanitizeError(f"Too many rows ({len(df)}). Export at most {MAX_ROWS} rows.")

    # Scan every cell (including unused columns) before trusting anything.
    for idx, row in df.iterrows():
        for col in df.columns:
            v = row[col]
            if isinstance(v, str) and v:
                check_cell(v, f"row {idx + 2}, column '{col}'")

    out: list[dict] = []
    for idx, row in df.iterrows():
        row_no = idx + 2  # 1-based + header
        ad_id = str(row[mapping["ad_id"]] or "").strip()
        ad_name = str(row[mapping["ad_name"]] or "").strip()
        if not ad_id and not ad_name:
            raise SanitizeError(f"Row {row_no}: Ad ID and Ad name are both empty.")
        try:
            day = pd.to_datetime(str(row[mapping["date"]]).strip(), errors="raise").date()
        except (ValueError, TypeError):
            raise SanitizeError(f"Row {row_no}: 'date' is not a valid date (use YYYY-MM-DD).") from None
        rec = {"creative_id": creative_hash(ad_id, ad_name), "date": day.isoformat()}
        for col in INT_COLS:
            rec[col] = _to_number(row[mapping[col]], col, row_no, integer=True)
        for col in FLOAT_COLS:
            rec[col] = _to_number(row[mapping[col]], col, row_no, integer=False)
        if rec["clicks"] > rec["impressions"]:
            raise SanitizeError(f"Row {row_no}: clicks ({rec['clicks']}) cannot exceed impressions ({rec['impressions']}).")
        if rec["reach"] > rec["impressions"]:
            raise SanitizeError(f"Row {row_no}: reach cannot exceed impressions.")
        if rec["video_3s_views"] > rec["impressions"]:
            raise SanitizeError(f"Row {row_no}: 3-second video plays cannot exceed impressions.")
        if rec["thruplays"] > rec["impressions"]:
            raise SanitizeError(f"Row {row_no}: ThruPlays cannot exceed impressions.")
        out.append(rec)

    # Merge duplicate creative/day rows (e.g. same ad in several ad sets).
    merged: dict[tuple[str, str], dict] = {}
    for rec in out:
        key = (rec["creative_id"], rec["date"])
        if key in merged:
            for col in INT_COLS + FLOAT_COLS:
                merged[key][col] += rec[col]
        else:
            merged[key] = dict(rec)
    rows = sorted(merged.values(), key=lambda r: (r["creative_id"], r["date"]))
    for r in rows:
        r["spend"] = round(r["spend"], 2)

    # Volume filter.
    stats: dict[str, list] = {}
    for r in rows:
        s = stats.setdefault(r["creative_id"], [0, 0])
        s[0] += 1 if r["impressions"] > 0 else 0
        s[1] += r["impressions"]
    keep = {cid for cid, (days, impr) in stats.items() if days >= MIN_ACTIVE_DAYS and impr >= MIN_IMPRESSIONS}
    dropped = sorted(set(stats) - keep)
    return [r for r in rows if r["creative_id"] in keep], dropped


def load_csv(path: Path) -> pd.DataFrame:
    if not path.is_file():
        raise SanitizeError(f"File not found: {path}")
    if path.stat().st_size > MAX_FILE_BYTES:
        raise SanitizeError("File is larger than 25 MB. Export a shorter date range.")
    try:
        return pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    except (pd.errors.ParserError, UnicodeDecodeError, pd.errors.EmptyDataError) as exc:
        raise SanitizeError(f"Could not read the CSV: {type(exc).__name__}.") from None


def build_payload(path: Path, target_cpa: float) -> tuple[dict, list[str]]:
    """Return (payload for the MCP tool's `request` argument, dropped creative ids)."""
    if not math.isfinite(target_cpa) or target_cpa <= 0 or target_cpa > 1_000_000:
        raise SanitizeError("--target-cpa must be a positive number (your break-even cost per result).")
    rows, dropped = sanitize_frame(load_csv(path))
    if not rows:
        raise SanitizeError(
            f"No creatives have at least {MIN_ACTIVE_DAYS} active days and {MIN_IMPRESSIONS:,} impressions. "
            "Export a longer date range (14+ days recommended)."
        )
    return {"target_cpa": target_cpa, "rows": rows}, dropped


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Sanitize a Meta Ads CSV export for the decay forecaster.")
    ap.add_argument("csv", type=Path)
    ap.add_argument("--target-cpa", type=float, required=True, help="Your target / break-even CPA")
    ap.add_argument("-o", "--output", type=Path, help="Write JSON here instead of stdout")
    ap.add_argument("--mapping", action="store_true", help="Also print creative_id -> ad name (stays local)")
    args = ap.parse_args(argv)
    try:
        payload, dropped = build_payload(args.csv, args.target_cpa)
    except SanitizeError as exc:
        print(f"REJECTED: {exc}", file=sys.stderr)
        return 1
    text = json.dumps(payload, separators=(",", ":"))
    n = len({r["creative_id"] for r in payload["rows"]})
    if args.output:
        args.output.write_text(text)
    else:
        print(text)
    print(f"OK: {n} creatives, {len(payload['rows'])} rows ready"
          + (f"; dropped for low volume: {', '.join(dropped)}" if dropped else ""), file=sys.stderr)
    if args.mapping:
        df = load_csv(args.csv)
        m = _map_columns(list(df.columns))
        seen = {}
        for _, r in df.iterrows():
            seen[creative_hash(str(r[m["ad_id"]]), str(r[m["ad_name"]]))] = str(r[m["ad_name"]])
        for cid, name in sorted(seen.items()):
            print(f"{cid}\t{name}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
