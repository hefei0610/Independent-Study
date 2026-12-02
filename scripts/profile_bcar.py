"""Profile official OSFI BCAR observations without assigning calendar dates."""

import argparse
import csv
import hashlib
import json
import math
import re
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen


ROOT = Path(__file__).resolve().parents[1]
RESOURCE = "fe7617f7-a676-4966-aae3-c4cfbab4b935"
API = "https://open.canada.ca/data/api/3/action/datastore_search"
CSV_URL = ("https://open.canada.ca/data/dataset/91ed76b4-a1a2-4f87-9c4c-59cd64f7a9de/"
           f"resource/{RESOURCE}/download/banks_quarterly_ba.csv")
BANKS = {"27997": "Royal Bank of Canada", "27999": "The Toronto-Dominion Bank",
         "28002": "National Bank of Canada"}
FIELDS = {
    "year": "Fiscal Year/",
    "quarter": "Fiscal Quarter",
    "id": "Id",
    "bank": "Total All Banks/Total Industry Groups/FIs",
    "group": "Industry Group",
    "return": "Return/",
    "dpa": "Data Point Address/",
    "label": "Data Point Address Label",
    "value": "Measure Value/",
}


def field(row, name):
    prefix = FIELDS[name]
    value = next((v for k, v in row.items() if k == prefix or k.startswith(prefix)), None)
    return "" if value is None else str(value)


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def api_page(filters, limit, offset):
    url = API + "?" + urlencode({"resource_id": RESOURCE, "filters": json.dumps(filters),
                                  "limit": limit, "offset": offset, "sort": "_id asc"})
    for attempt in range(3):
        try:
            with urlopen(url, timeout=60) as response:
                body = json.load(response)
            if not body.get("success"):
                raise RuntimeError(body)
            return body["result"]
        except Exception:
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)


def fetch_api(page_size=1000):
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    path = ROOT / "data" / "raw" / f"bcar_api_selected_{stamp}.jsonl"
    partial = path.with_suffix(".jsonl.part")
    path.parent.mkdir(parents=True, exist_ok=True)
    totals = {}
    seen = set()
    with partial.open("x", encoding="utf-8", newline="\n") as stream:
        for bank_id, name in BANKS.items():
            filters = {"Id": bank_id}
            offset = 0
            expected = None
            previous_id = None
            while expected is None or offset < expected:
                result = api_page(filters, page_size, offset)
                count = int(result["total"])
                if expected is not None and count != expected:
                    raise RuntimeError(f"API total changed for {name}: {expected} -> {count}")
                expected = count
                records = result["records"]
                if not records or len(records) > min(page_size, expected - offset):
                    raise RuntimeError(f"API page size inconsistent for {name} at {offset}")
                for row in records:
                    record_id = row.get("_id")
                    if (row.get("Id") != bank_id or not isinstance(record_id, int)
                            or record_id in seen or
                            (previous_id is not None and record_id <= previous_id)):
                        raise RuntimeError(f"API identity/duplicate error for {name} at {offset}")
                    seen.add(record_id)
                    previous_id = record_id
                    stream.write(json.dumps(row, ensure_ascii=False) + "\n")
                offset += len(records)
            if offset != expected:
                raise RuntimeError(f"API incomplete for {name}: {offset}/{expected}")
            totals[name] = offset
    partial.replace(path)
    manifest = {"source": API, "resource_id": RESOURCE, "retrieved_utc": stamp,
                "filters": {"Id": BANKS}, "sort": "_id asc", "page_size": page_size,
                "records": totals, "row_count": sum(totals.values()), "sha256": digest(path),
                "bytes": path.stat().st_size, "snapshot": str(path.relative_to(ROOT))}
    path.with_suffix(".manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return path


def fetch_csv():
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    path = ROOT / "data" / "raw" / f"banks_quarterly_ba_{stamp}.csv"
    partial = path.with_suffix(".csv.part")
    path.parent.mkdir(parents=True, exist_ok=True)
    with urlopen(CSV_URL, timeout=180) as response, partial.open("xb") as stream:
        headers = {key: response.headers.get(key) for key in ("ETag", "Last-Modified", "Content-Length")}
        for chunk in iter(lambda: response.read(1024 * 1024), b""):
            stream.write(chunk)
    partial.replace(path)
    row_count = sum(1 for _ in records(path))
    manifest = {"source": CSV_URL, "retrieved_utc": stamp, "sha256": digest(path),
                "bytes": path.stat().st_size, "row_count": row_count, "http_headers": headers,
                "snapshot": str(path.relative_to(ROOT))}
    path.with_suffix(".manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return path


def records(path):
    if path.suffix.lower() == ".csv":
        with path.open(encoding="utf-8-sig", newline="") as stream:
            yield from csv.DictReader(stream)
    else:
        with path.open(encoding="utf-8") as stream:
            for line in stream:
                yield json.loads(line)


def selected_signatures(path):
    names = ("year", "quarter", "id", "bank", "group", "return", "dpa", "label", "value")
    return Counter(tuple(field(row, name) for name in names)
                   for row in records(path) if field(row, "id") in BANKS)


def profile(path):
    banks = defaultdict(lambda: {"names": Counter(), "groups": Counter(), "rows": 0,
                                  "periods": set()})
    candidates = defaultdict(lambda: {"labels": Counter(), "rows": 0, "periods": set(),
                                       "values": Counter(), "bank_rows": Counter()})
    coverage = defaultdict(lambda: {"rows": 0, "values": [], "labels": Counter()})
    all_names = Counter()
    all_groups = Counter()
    all_labels = defaultdict(Counter)
    duplicate_keys = Counter()
    all_selected_keys = Counter()
    selected_values = Counter()
    source_examples = []
    n = 0
    for row in records(path):
        n += 1
        bank_id, name, group = field(row, "id"), field(row, "bank"), field(row, "group")
        year, quarter, dpa = field(row, "year"), field(row, "quarter"), field(row, "dpa")
        label, value = field(row, "label"), field(row, "value")
        period = f"{year} {quarter}"
        all_names[name] += 1
        all_groups[group] += 1
        all_labels[dpa][label] += 1
        if bank_id not in BANKS:
            continue
        b = banks[bank_id]
        b["names"][name] += 1
        b["groups"][group] += 1
        b["rows"] += 1
        b["periods"].add(period)
        all_selected_keys[(bank_id, year, quarter, dpa)] += 1
        try:
            if not math.isfinite(float(value)):
                raise ValueError("non-finite")
            selected_values["numeric"] += 1
        except ValueError:
            selected_values["blank" if not value.strip() else "non_numeric"] += 1
        if not re.search(r"capital ratio|Tier 1 Ratio|Total Ratio", label, re.I):
            continue
        c = candidates[dpa]
        c["labels"][label] += 1
        c["rows"] += 1
        c["periods"].add(period)
        c["bank_rows"][bank_id] += 1
        try:
            if not math.isfinite(float(value)):
                raise ValueError("non-finite")
            c["values"]["numeric"] += 1
        except ValueError:
            c["values"]["blank" if not value.strip() else "non_numeric"] += 1
        key = (bank_id, year, quarter, dpa)
        duplicate_keys[key] += 1
        cell = coverage[(bank_id, dpa, period)]
        cell["rows"] += 1
        cell["values"].append(value)
        cell["labels"][label] += 1
        if year in {"2023", "2024", "2025", "2026"} and len(source_examples) < 12:
            source_examples.append({"id": bank_id, "name": name, "group": group,
                                    "year": year, "quarter": quarter, "dpa": dpa,
                                    "label": label, "value": value, "api_row_id": row.get("_id")})
    result = {
        "source_file": str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path),
        "sha256": digest(path), "total_rows": n,
        "selected_banks": {k: {"names": dict(v["names"]), "groups": dict(v["groups"]),
                               "rows": v["rows"], "periods": sorted(v["periods"])}
                           for k, v in banks.items()},
        "candidate_dpas": {k: {"labels": dict(v["labels"]), "all_source_labels": dict(all_labels[k]),
                                "rows": v["rows"], "periods": sorted(v["periods"]),
                                "values": dict(v["values"]), "bank_rows": dict(v["bank_rows"])}
                            for k, v in candidates.items()},
        "coverage": [{"id": k[0], "dpa": k[1], "period": k[2], "rows": v["rows"],
                      "values": v["values"], "labels": dict(v["labels"])}
                     for k, v in sorted(coverage.items())],
        "duplicate_keys": [{"key": k, "rows": v} for k, v in duplicate_keys.items() if v > 1],
        "all_selected_duplicate_keys": [{"key": k, "rows": v} for k, v in all_selected_keys.items() if v > 1],
        "all_selected_values": dict(selected_values),
        "examples": source_examples,
        "aggregate_examples": {k: v for k, v in all_names.items() if k.startswith("Total ")},
        "groups": dict(all_groups),
    }
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, help="Official CSV under data/inbox or a saved CSV/JSONL snapshot")
    parser.add_argument("--source", choices=["auto", "api", "csv"], default="auto")
    parser.add_argument("--output", type=Path, default=ROOT / "data" / "profile.json")
    parser.add_argument("--compare", type=Path, help="Compare selected-bank rows to another official snapshot")
    args = parser.parse_args()
    if args.input:
        path = args.input.resolve()
    elif args.source in {"auto", "api"}:
        try:
            path = fetch_api()
        except Exception as exc:
            if args.source == "api":
                raise
            print(f"API unavailable ({exc}); downloading official CSV", file=sys.stderr)
            path = fetch_csv()
    else:
        candidates = sorted((ROOT / "data" / "inbox").glob("*.csv"))
        path = candidates[-1] if candidates else fetch_csv()
    result = profile(path)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Profiled {result['total_rows']} rows from {path}")
    print(f"SHA256 {result['sha256']}")
    print(f"Selected IDs: {', '.join(result['selected_banks'])}; candidate DPAs: {', '.join(result['candidate_dpas'])}")
    print(f"Coverage cells: {len(result['coverage'])}; duplicate keys: {len(result['duplicate_keys'])}")
    print(f"Report: {args.output}")
    if args.compare:
        left = selected_signatures(path)
        right = selected_signatures(args.compare.resolve())
        only_left, only_right = sum((left - right).values()), sum((right - left).values())
        print(f"Selected-bank comparison: {sum(left.values())} vs {sum(right.values())} rows; "
              f"only input={only_left}, only compare={only_right}")
        if only_left or only_right:
            raise SystemExit(1)


if __name__ == "__main__":
    main()
