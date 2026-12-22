#!/usr/bin/env python3
"""Executa ETL local sem Airflow para desenvolvimento e depuração."""
from __future__ import annotations

import argparse
import sys
import json
import os
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from enem_etl.download import download_dataset
from enem_etl.load import load_to_postgres
from enem_etl.transform import transform_archive


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--year", type=int, default=int(os.getenv("ENEM_YEAR", "2025")))
    parser.add_argument("--url", default=os.getenv("ENEM_SOURCE_URL"))
    parser.add_argument("--connection", default=os.getenv("ENEM_DW_CONN"))
    parser.add_argument("--min-group-size", type=int, default=int(os.getenv("ENEM_MIN_GROUP_SIZE", "5")))
    args = parser.parse_args()

    if not args.connection:
        raise SystemExit("Defina ENEM_DW_CONN para carregar no PostgreSQL.")
    root = Path(__file__).resolve().parents[1]
    raw_dir = root / "data" / "raw"
    processed_dir = root / "data" / "processed" / f"ano={args.year}"
    manifest = download_dataset(args.year, raw_dir, args.url)
    zip_path = raw_dir / manifest["arquivo"]
    report = transform_archive(
        zip_path,
        processed_dir / "fato_desempenho_uf.parquet",
        processed_dir / "relatorio_qualidade.json",
        min_group_size=args.min_group_size,
        expected_year=args.year,
    )
    load = load_to_postgres(
        processed_dir / "fato_desempenho_uf.parquet",
        args.connection,
    )
    print(json.dumps({"download": manifest, "transform": report, "load": load}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
