"""Evaluate a labeled Q3 event dataset from a JSON file."""

import argparse
import json
from pathlib import Path
import sys

from interface import gait_risk


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", help="UTF-8 JSON path, or - for standard input")
    args = parser.parse_args()
    raw = sys.stdin.read() if args.input == "-" else Path(args.input).read_text(encoding="utf-8-sig")
    dataset = json.loads(raw)
    data_kind = dataset["data_kind"]
    if data_kind not in {"constructed", "observed"}:
        raise ValueError("data_kind must be constructed or observed")
    config = dataset["inputs"]
    result = {
        "data_kind": data_kind,
        "trajectory_source": dataset.get("trajectory_source"),
        "inputs": config,
        "result": gait_risk({}, config, observed=data_kind == "observed"),
    }
    print(json.dumps(result, ensure_ascii=True, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
