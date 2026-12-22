#!/usr/bin/env python3
"""Baixa o pacote oficial de microdados do Inep."""
from __future__ import annotations

import argparse
import sys
import json
import os
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from enem_etl.download import download_dataset


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--year", type=int, default=int(os.getenv("ENEM_YEAR", "2025")))
    parser.add_argument("--url", default=os.getenv("ENEM_SOURCE_URL"))
    parser.add_argument("--output-dir", type=Path, default=Path("data/raw"))
    args = parser.parse_args()
    manifest = download_dataset(args.year, args.output_dir, args.url)
    print(json.dumps(manifest, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
