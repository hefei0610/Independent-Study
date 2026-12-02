"""Inventory BCAR DPA labels and fiscal coverage from a frozen API JSONL file."""

import argparse
import json
import re
from collections import defaultdict
from decimal import Decimal, InvalidOperation
from pathlib import Path

from profile_bcar import BANKS, field, records


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT = ROOT / "data" / "raw" / "bcar_api_selected_20261123T050240Z.jsonl"
PATTERN = re.compile(r"(?:tier 1|cet1|common equity|total capital|risk.weighted assets|tlac|capital ratio|total ratio)", re.I)


def profile(path):
    grouped = defaultdict(lambda: {"labels": set(), "periods": defaultdict(set), "values": [], "rows": 0})
    for row in records(path):
        bank_id = field(row, "id")
        if bank_id not in BANKS:
            continue
        dpa = field(row, "dpa")
        label = field(row, "label")
        if not PATTERN.search(label):
            continue
        item = grouped[dpa]
        item["labels"].add(label)
        item["periods"][bank_id].add((field(row, "year"), field(row, "quarter")))
        value = field(row, "value")
        if value and len(item["values"]) < 3:
            item["values"].append(value)
        item["rows"] += 1
    result = []
    for dpa, item in grouped.items():
        result.append({"dpa": dpa, "labels": sorted(item["labels"]), "rows": item["rows"],
                       "banks": {bank: {"count": len(periods),
                                        "first": min(periods) if periods else None,
                                        "last": max(periods) if periods else None}
                                 for bank, periods in item["periods"].items()},
                       "sample_values": item["values"]})
    return sorted(result, key=lambda item: (0, int(item["dpa"])) if item["dpa"].isdigit()
                  else (1, item["dpa"]))


def audit(path, dpas):
    observations = defaultdict(dict)
    labels = defaultdict(lambda: defaultdict(set))
    duplicates = []
    for row in records(path):
        bank = field(row, "id")
        dpa = field(row, "dpa")
        if bank not in BANKS or dpa not in dpas:
            continue
        year = int(field(row, "year"))
        quarter = int(field(row, "quarter")[1])
        period = (year, quarter)
        key = (bank, dpa, period)
        if key in observations[dpa]:
            duplicates.append(key)
        observations[dpa][key] = row
        labels[dpa][field(row, "label")].add(period)
    for dpa in dpas:
        rows = observations[dpa]
        print(f"\nDPA {dpa}; rows={len(rows)}; duplicates={len([x for x in duplicates if x[1] == dpa])}")
        for label, periods in sorted(labels[dpa].items()):
            print(f"  LABEL {min(periods)}..{max(periods)}: {label}")
        for bank in BANKS:
            bank_rows = {period: row for (id_, code, period), row in rows.items()
                         if id_ == bank and code == dpa}
            blank = sum(not field(row, "value") for row in bank_rows.values())
            invalid = 0
            for row in bank_rows.values():
                value = field(row, "value")
                if value:
                    try:
                        Decimal(value)
                    except InvalidOperation:
                        invalid += 1
            periods = sorted(bank_rows)
            print(f"  {bank}: {len(periods)} periods {periods[0] if periods else None}.."
                  f"{periods[-1] if periods else None}, blanks={blank}, invalid={invalid}")
            for year in range(2023, 2027):
                cells = " ".join(f"Q{quarter}:{'Y' if (year, quarter) in bank_rows else '-'}"
                                 for quarter in range(1, 5))
                print(f"    {year} {cells}")
            for period in ((2023, 1), (2023, 2), (2026, 3)):
                if period in bank_rows:
                    print(f"    example {period}: {field(bank_rows[period], 'value')}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--list-period", help="Print all RBC rows for one exact fiscal-quarter label")
    parser.add_argument("--audit-dpas", help="Comma-separated DPA list for fiscal coverage audit")
    args = parser.parse_args()
    if args.list_period:
        for row in records(args.input):
            if field(row, "id") == "27997" and field(row, "quarter") == args.list_period:
                print(f'{field(row, "dpa"):>12} {field(row, "label")} = {field(row, "value")}')
        return
    if args.audit_dpas:
        audit(args.input, args.audit_dpas.split(","))
        return
    result = profile(args.input)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    for item in result:
        counts = ",".join(f"{bank}:{item['banks'].get(bank, {}).get('count', 0)}" for bank in BANKS)
        print(f"{item['dpa']:>6} [{counts}] {item['labels']}")


if __name__ == "__main__":
    main()
