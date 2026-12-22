"""Carga idempotente dos agregados Parquet para PostgreSQL."""
from __future__ import annotations

import re
from pathlib import Path

import pandas as pd
from sqlalchemy import create_engine, text


def load_to_postgres(
    parquet_path: str | Path,
    connection_string: str,
    target_table: str = "fato_desempenho_uf",
) -> dict:
    """Substitui somente a edição reprocessada; staging e target em transação."""
    if not re.fullmatch(r"[a-z][a-z0-9_]*", target_table):
        raise ValueError("Nome de tabela inválido.")
    data = pd.read_parquet(parquet_path)
    if data.empty:
        raise ValueError("Parquet sem registros; a carga foi cancelada.")
    years = sorted(pd.to_numeric(data["ano"], errors="coerce").dropna().unique().tolist())
    if len(years) != 1:
        raise ValueError(f"A carga deve conter uma única edição ENEM; anos encontrados: {years}.")
    year = int(years[0])
    staging_table = f"stg_enem_{year}"
    columns = list(data.columns)
    column_sql = ", ".join(f'"{col}"' for col in columns)

    engine = create_engine(connection_string, pool_pre_ping=True)
    try:
        with engine.begin() as connection:
            data.to_sql(staging_table, connection, if_exists="replace", index=False)
            connection.execute(
                text(
                    f'CREATE TABLE IF NOT EXISTS "{target_table}" '
                    f'(LIKE "{staging_table}" INCLUDING ALL)'
                )
            )
            connection.execute(
                text(f'DELETE FROM "{target_table}" WHERE ano = :year'),
                {"year": year},
            )
            connection.execute(
                text(
                    f'INSERT INTO "{target_table}" ({column_sql}) '
                    f'SELECT {column_sql} FROM "{staging_table}"'
                )
            )
            connection.execute(text(f'DROP TABLE "{staging_table}"'))
        return {
            "tabela": target_table,
            "ano": year,
            "linhas_carregadas": int(len(data)),
            "status": "success",
        }
    finally:
        engine.dispose()
