"""DAG local para orquestrar download, validação, transformação e carga do ENEM."""
from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

from airflow import DAG
from airflow.operators.python import PythonOperator

from enem_etl.download import download_dataset
from enem_etl.load import load_to_postgres
from enem_etl.transform import inspect_archive, transform_archive

BASE_DIR = Path(os.getenv("AIRFLOW_HOME", "/opt/airflow"))
RAW_DIR = BASE_DIR / "data" / "raw"
YEAR = int(os.getenv("ENEM_YEAR", "2025"))
SOURCE_URL = os.getenv("ENEM_SOURCE_URL")
DW_CONNECTION = os.getenv(
    "ENEM_DW_CONN",
    "postgresql+psycopg2://airflow:airflow_dev_only_change_me@postgres/enem_dw",
)
MIN_GROUP_SIZE = int(os.getenv("ENEM_MIN_GROUP_SIZE", "5"))


def download_task(**context) -> str:
    manifest = download_dataset(YEAR, RAW_DIR, SOURCE_URL)
    return str(RAW_DIR / manifest["arquivo"])


def inspect_task(**context) -> dict:
    zip_path = context["ti"].xcom_pull(task_ids="download")
    inspection = inspect_archive(zip_path)
    return {
        "membro_csv": inspection["membro_csv"],
        "encoding": inspection["encoding"],
        "delimitador": inspection["delimitador"],
        "colunas": inspection["colunas"],
    }


def transform_task(**context) -> str:
    zip_path = context["ti"].xcom_pull(task_ids="download")
    destination = BASE_DIR / "data" / "processed" / f"ano={YEAR}"
    output_path = destination / "fato_desempenho_uf.parquet"
    report_path = destination / "relatorio_qualidade.json"
    transform_archive(
        zip_path,
        output_path,
        report_path,
        min_group_size=MIN_GROUP_SIZE,
        expected_year=YEAR,
    )
    return str(output_path)


def load_task(**context) -> dict:
    parquet_path = context["ti"].xcom_pull(task_ids="transform")
    return load_to_postgres(parquet_path, DW_CONNECTION)


default_args = {
    "owner": "data-engineering",
    "depends_on_past": False,
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
}

with DAG(
    dag_id="enem_microdados_etl",
    description="ETL incremental por edição dos microdados públicos do ENEM",
    default_args=default_args,
    start_date=datetime(2025, 1, 1, tzinfo=timezone.utc),
    schedule=None,
    catchup=False,
    max_active_runs=1,
    tags=["inep", "enem", "etl", "educacao"],
) as dag:
    download = PythonOperator(
        task_id="download",
        python_callable=download_task,
    )
    inspect = PythonOperator(
        task_id="inspect",
        python_callable=inspect_task,
    )
    transform = PythonOperator(
        task_id="transform",
        python_callable=transform_task,
    )
    load = PythonOperator(
        task_id="load",
        python_callable=load_task,
    )

    download >> inspect >> transform >> load
