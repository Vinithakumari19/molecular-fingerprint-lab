"""Validate a staged CSV and optionally its publication and raw evidence."""

import argparse
import csv
from pathlib import Path

from backend.publication import load_publication
from backend.schema import ROOT, require, validate_csv


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "csv", nargs="?", type=Path, default=ROOT / "data/hydration_features.csv"
    )
    parser.add_argument(
        "--benchmark",
        type=Path,
        help="Check the JSON publication and replay the ML evaluation",
    )
    parser.add_argument(
        "--raw", type=Path, help="Also check verified run folders against JSON"
    )
    args = parser.parse_args()
    if args.raw and not args.benchmark:
        parser.error("--raw needs --benchmark")
    try:
        records = validate_csv(args.csv)
        print(f"PASS CSV: {len(records)} runs, 22 fields, unique trajectory digests")
        if args.benchmark:
            payload = load_publication(args.csv, args.benchmark)
            require(
                payload["ml_status"] == "verified", f"ML report {payload['ml_status']}"
            )
            print(
                "PASS publication: protocol, RDFs, summary statistics and grouped ML replay"
            )
            if args.raw:
                from ml.evaluate import read_run

                for r in payload["runs"]:
                    m, s = r["molecule"], r["seed"]
                    require(
                        read_run(args.raw, m, s) == r,
                        f"Raw record mismatch for {m} {s}",
                    )
                    print(f"PASS {m} {s}: 7 file digests and published run match")
    except (
        OSError,
        KeyError,
        IndexError,
        TypeError,
        ValueError,
        ArithmeticError,
        csv.Error,
    ) as exc:
        parser.exit(1, f"FAIL: {exc}\n")


if __name__ == "__main__":
    main()
