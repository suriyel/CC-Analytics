#!/usr/bin/env python3
"""Check required configurations for features in feature-list.json.

This script reads the required_configs array from feature-list.json and verifies
that all required environment variables and files are present.

Usage:
    python scripts/check_configs.py feature-list.json [--feature <id>]

Exit codes:
    0 — all required configs present (or none required)
    1 — one or more required configs missing
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path


def load_feature_list(path: str) -> dict:
    """Load and parse the feature-list.json file."""
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def check_config(config: dict) -> list[str]:
    """Check a single config entry. Returns list of error messages (empty = pass)."""
    errors: list[str] = []
    name = config.get("name", "<unnamed>")
    config_type = config.get("type", "env")
    check_hint = config.get("check_hint", "")

    if config_type == "env":
        value = os.environ.get(name, "")
        if not value:
            errors.append(
                f"  MISSING env var: {name}\n"
                f"    Hint: {check_hint}"
            )
    elif config_type == "file":
        file_path = Path(name)
        if not file_path.exists():
            errors.append(
                f"  MISSING file: {name}\n"
                f"    Hint: {check_hint}"
            )
        elif file_path.stat().st_size == 0:
            errors.append(
                f"  EMPTY file: {name}\n"
                f"    Hint: {check_hint}"
            )
    else:
        errors.append(f"  UNKNOWN config type '{config_type}' for: {name}")

    return errors


def check_configs_for_feature(feature_list: dict, feature_id: int | None) -> list[str]:
    """Check configs, optionally filtered to a specific feature. Returns error messages."""
    all_configs = feature_list.get("required_configs", [])
    errors: list[str] = []

    if feature_id is not None:
        # Filter configs relevant to this feature
        relevant_configs = [
            c for c in all_configs
            if feature_id in c.get("required_by", [])
        ]
        if not relevant_configs:
            return []
        for config in relevant_configs:
            errors.extend(check_config(config))
    else:
        # Check all configs
        for config in all_configs:
            errors.extend(check_config(config))

    return errors


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Check required configurations for features"
    )
    parser.add_argument(
        "feature_list",
        help="Path to feature-list.json"
    )
    parser.add_argument(
        "--feature",
        type=int,
        default=None,
        help="Check configs only for a specific feature ID"
    )
    args = parser.parse_args()

    feature_list = load_feature_list(args.feature_list)
    errors = check_configs_for_feature(feature_list, args.feature)

    if errors:
        print("Required configuration(s) missing:")
        for error in errors:
            print(error)
        return 1

    if args.feature is not None:
        print(f"All required configs present for feature #{args.feature}.")
    else:
        print("All required configs present.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
