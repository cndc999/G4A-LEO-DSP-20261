"""
Generate 50 LEO satellite positioning test cases.

Dataset:
    L0: 10 cases
    L1: 10 cases
    L2: 10 cases
    L3: 10 cases
    L4: 10 cases

Each case contains a complete satellite pass:
    input/iq.bin
    input/ephemeris.csv
    input/meta.json

    truth/ground_truth.json
    truth/truth_doppler.csv

The scenario plan is private.
Only input/ should be shared with other teams.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.data_generator.generate import generate_case
from src.evaluator.validate import validate_case

# 1. DATASET CONFIGURATION

ERROR_LEVELS = ("L0", "L1", "L2", "L3", "L4")

CASES_PER_LEVEL = 3

TOTAL_CASES = len(ERROR_LEVELS) * CASES_PER_LEVEL

PUBLIC_COLUMNS = (
    "case_id",
    "error_level",
    "interface_version",
    "fs_hz",
    "fc_hz",
    "t0_utc",
    "duration_s",
    "num_samples",
    "iq_bytes",
    "cn0_dbhz_tca",
)

# 2. SELECT CASES_PER_LEVEL CASES FROM EACH ERROR LEVEL

def select_cases(plan: list[dict]) -> list[dict]:
    """
    Select CASES_PER_LEVEL scenarios for each level L0-L4.

    The original 100-case plan contains 20 scenarios
    per level. This function keeps the first CASES_PER_LEVEL.
    """

    selected = []

    for level in ERROR_LEVELS:

        level_cases = [
            config
            for config in plan
            if config["error_level"] == level
        ]

        assert len(level_cases) >= CASES_PER_LEVEL

        selected.extend(level_cases[:CASES_PER_LEVEL])

    assert len(selected) == TOTAL_CASES

    case_ids = [config["case_id"] for config in selected]

    assert len(case_ids) == len(set(case_ids))

    return selected



# 3. OUTPUT DIRECTORY


def get_case_directory(
    output_root: Path,
    config: dict,
) -> Path:
    """
    L0 -> data/baseline/
    L1-L4 -> data/advanced/
    """

    level = config["error_level"]

    category = (
        "baseline"
        if level == "L0"
        else "advanced"
    )

    return (
        output_root
        / "data"
        / category
        / config["case_id"]
    )

# 4. PUBLIC METADATA

def create_public_record(
    config: dict,
    result: dict,
) -> dict:
    """
    Record public information only.

    Receiver ground truth is never included
    in the public manifest.
    """
    num_samples = result["num_samples"]

    return {
        "case_id": config["case_id"],
        "error_level": config["error_level"],
        "interface_version": config["interface_version"],
        "fs_hz": config["fs_hz"],
        "fc_hz": config["fc_hz"],
        "t0_utc": config["t0_utc"],
        "duration_s": round(result["duration_s"], 6),
        "num_samples": num_samples,
        "iq_bytes": num_samples * 8,
        "cn0_dbhz_tca": config["cn0_dbhz_tca"],
    }

def save_manifest(
    records: list[dict],
    output_root: Path,
) -> Path:

    manifest_dir = (
        output_root
        / "data"
        / "tests"
        / "challenge_15"
    )

    manifest_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    manifest_path = manifest_dir / "manifest_public.csv"

    with manifest_path.open(
        "w",
        encoding="utf-8",
        newline="",
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=PUBLIC_COLUMNS,
        )

        writer.writeheader()
        writer.writerows(records)

    return manifest_path

def generate_dataset(
    plan: list[dict],
    output_root: Path,
    validate: bool,
) -> None:

    selected_cases = select_cases(plan)

    records = []

    for index, config in enumerate(
        selected_cases,
        start=1,
    ):

        case_id = config["case_id"]
        level = config["error_level"]

        case_dir = get_case_directory(
            output_root,
            config,
        )

        print(
            f"[{index:02d}/{TOTAL_CASES}] "
            f"Generating {case_id} ({level})",
            flush=True,
        )

        # Generate the complete satellite pass.
        result = generate_case(
            config,
            case_dir,
        )

        # Validate generated data.
        if validate:
            validate_case(case_dir)

        # Collect public metadata.
        record = create_public_record(
            config,
            result,
        )

        records.append(record)

        print(
            f"  Duration : {result['duration_s']:.2f} s\n"
            f"  IQ samples: {result['num_samples']:,}\n"
            f"  IQ size   : {result['iq_mb']:.2f} MB\n"
        )

    manifest_path = save_manifest(
        records,
        output_root,
    )

    print("=" * 55)
    print(f"Generated: {len(records)} cases")

    for level in ERROR_LEVELS:

        count = sum(
            record["error_level"] == level
            for record in records
        )

        print(f"{level}: {count} cases")

    total_bytes = sum(
        record["iq_bytes"]
        for record in records
    )

    print(
        f"Total IQ size: {total_bytes / 1e9:.3f} GB"
    )

    print(f"Manifest: {manifest_path}")

    print("=" * 55)

def main() -> None:

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--plan",
        type=Path,
        required=True,
        help="Path to private challenge scenario plan",
    )

    parser.add_argument(
        "--output-root",
        type=Path,
        default=ROOT,
    )

    parser.add_argument(
        "--validate",
        action="store_true",
    )

    args = parser.parse_args()

    plan = json.loads(
        args.plan.read_text(
            encoding="utf-8",
        )
    )

    generate_dataset(
        plan=plan,
        output_root=args.output_root,
        validate=args.validate,
    )


if __name__ == "__main__":
    main()