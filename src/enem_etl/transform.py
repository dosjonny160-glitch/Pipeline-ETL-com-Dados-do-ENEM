"""Transformação em chunks e agregação analítica por UF e perfil."""
from __future__ import annotations

import csv
import json
import re
import zipfile
from collections import Counter
from io import BytesIO
from pathlib import Path

import pandas as pd

from .schema import AREAS, UF_CODES, resolve_schema

GROUP_COLUMNS = [
    "ano", "uf", "sexo", "faixa_etaria", "cor_raca",
    "tipo_escola", "situacao_conclusao",
]
OUTPUT_COLUMNS = GROUP_COLUMNS + ["total_inscritos", "grupo_suprimido"]
for _area in AREAS:
    OUTPUT_COLUMNS.extend(
        [f"participantes_{_area}", f"notas_validas_{_area}", f"nota_media_{_area}"]
    )


def normalize_uf(value: object) -> str:
    if pd.isna(value):
        return "Não informada"
    text = str(value).strip().upper()
    if re.fullmatch(r"\d+\.0", text):
        text = text[:-2]
    if text in UF_CODES.values():
        return text
    if re.fullmatch(r"\d{1,2}", text):
        return UF_CODES.get(text.zfill(2), "Não informada")
    return "Não informada"


def find_microdata_csv(archive: zipfile.ZipFile) -> str:
    candidates = [
        item.filename for item in archive.infolist()
        if item.filename.lower().endswith(".csv")
        and "microdados" in Path(item.filename).name.lower()
    ]
    if len(candidates) == 1:
        return candidates[0]
    if not candidates:
        csvs = [
            item.filename for item in archive.infolist()
            if item.filename.lower().endswith(".csv")
        ]
        if len(csvs) == 1:
            return csvs[0]
    raise ValueError(
        "Não foi possível identificar unicamente o CSV de microdados. "
        f"Arquivos CSV encontrados: {candidates}"
    )


def detect_delimiter(sample: bytes, encoding: str) -> str:
    text = sample.decode(encoding, errors="strict")
    first_line = text.splitlines()[0] if text.splitlines() else ""
    try:
        return csv.Sniffer().sniff(first_line, delimiters=";,\t|").delimiter
    except csv.Error:
        counts = {delimiter: first_line.count(delimiter) for delimiter in ";,\t|"}
        delimiter = max(counts, key=counts.get)
        if counts[delimiter] == 0:
            raise ValueError("Não foi possível identificar o delimitador do arquivo CSV.")
        return delimiter


def inspect_archive(zip_path: str | Path) -> dict:
    """Valida ZIP, encontra CSV e reconhece encoding/delimitador/campos."""
    with zipfile.ZipFile(zip_path) as archive:
        member = find_microdata_csv(archive)
        with archive.open(member) as file:
            sample = file.read(256 * 1024)
        last_error: Exception | None = None
        for encoding in ("utf-8-sig", "latin-1"):
            try:
                delimiter = detect_delimiter(sample, encoding)
                header = pd.read_csv(
                    BytesIO(sample), sep=delimiter, encoding=encoding, nrows=0
                ).columns.tolist()
                schema = resolve_schema(header)
                return {
                    "membro_csv": member,
                    "encoding": encoding,
                    "delimitador": delimiter,
                    "colunas": header,
                    "schema": schema,
                    "tamanho_csv_bytes": archive.getinfo(member).file_size,
                }
            except (UnicodeDecodeError, ValueError, pd.errors.ParserError) as exc:
                last_error = exc
        raise ValueError(f"Não foi possível inspecionar o CSV de microdados: {last_error}")


def _canonical_chunk(chunk: pd.DataFrame, schema: dict) -> tuple[pd.DataFrame, dict]:
    data = pd.DataFrame(index=chunk.index)
    data["ano"] = pd.to_numeric(chunk[schema["ano"]], errors="coerce")
    data["uf"] = chunk[schema["uf"]].map(normalize_uf)
    if data["ano"].isna().any():
        raise ValueError("Há linhas sem ano válido; a edição não pode ser agregada com segurança.")
    data["ano"] = data["ano"].astype("int16")

    diagnostics = {
        "linhas_lidas": int(len(chunk)),
        "ufs_nao_identificadas": int(data["uf"].eq("Não informada").sum()),
        "notas_invalidas_por_area": {},
        "codigos_presenca_nao_mapeados": {},
    }

    for canonical in GROUP_COLUMNS[2:]:
        source_col = schema.get(canonical)
        if source_col is None:
            data[canonical] = "Não informado"
        else:
            values = chunk[source_col].astype("string").str.strip()
            data[canonical] = values.fillna("Não informado").replace("", "Não informado")

    data["total_inscritos"] = 1
    active_areas = []
    for suffix, area in schema["areas"].items():
        presence_col = area["presenca"]
        score_col = area["nota"]
        if presence_col is None and score_col is None:
            continue

        if presence_col is not None:
            presence = pd.to_numeric(chunk[presence_col], errors="coerce")
            known_codes = presence.isin([0, 1, 2])
            unknown_codes = presence.notna() & ~known_codes
            diagnostics["codigos_presenca_nao_mapeados"][suffix] = int(
                unknown_codes.sum()
            )
            if unknown_codes.any():
                examples = sorted(presence.loc[unknown_codes].unique().tolist())[:5]
                raise ValueError(
                    f"Códigos de presença não reconhecidos em {suffix}: {examples}. "
                    "Confira o Leia-me da edição do ENEM antes de continuar."
                )
            present = presence.eq(1)
            participants = present.astype("int64")
        else:
            present = pd.Series(True, index=chunk.index)
            participants = pd.Series(0, index=chunk.index, dtype="int64")

        if score_col is not None:
            score = pd.to_numeric(chunk[score_col], errors="coerce")
            invalid_score = score.notna() & ((score < 0) | (score > 1000))
            diagnostics["notas_invalidas_por_area"][suffix] = int(invalid_score.sum())
            score = score.mask(invalid_score)
            eligible_score = score.notna() & present
            data[f"soma_nota_{suffix}"] = score.where(eligible_score, 0.0)
            data[f"notas_validas_{suffix}"] = eligible_score.astype("int64")
            if presence_col is None:
                participants = score.notna().astype("int64")
        else:
            data[f"soma_nota_{suffix}"] = 0.0
            data[f"notas_validas_{suffix}"] = 0

        data[f"participantes_{suffix}"] = participants
        active_areas.append(suffix)

    return data, {"active_areas": active_areas, **diagnostics}


def aggregate_chunk(chunk: pd.DataFrame, schema: dict) -> tuple[pd.DataFrame, dict]:
    """Gera somas/contagens parciais; médias são calculadas após unir os chunks."""
    data, diagnostics = _canonical_chunk(chunk, schema)
    sum_columns = [
        col for col in data.columns
        if col.startswith(("soma_nota_", "notas_validas_", "participantes_"))
    ] + ["total_inscritos"]
    grouped = (
        data.groupby(GROUP_COLUMNS, dropna=False, observed=True)[sum_columns]
        .sum()
        .reset_index()
    )
    diagnostics["grupos_agregados"] = int(len(grouped))
    return grouped, diagnostics


def finalize_aggregates(partials: list[pd.DataFrame], min_group_size: int = 5) -> pd.DataFrame:
    if int(min_group_size) < 1:
        raise ValueError("O tamanho mínimo de grupo deve ser um inteiro positivo.")
    if not partials:
        raise ValueError("Não há dados agregados para consolidar.")
    combined = pd.concat(partials, ignore_index=True)
    sum_columns = [
        col for col in combined.columns
        if col.startswith(("soma_nota_", "notas_validas_", "participantes_"))
    ] + ["total_inscritos"]
    result = (
        combined.groupby(GROUP_COLUMNS, dropna=False, observed=True)[sum_columns]
        .sum()
        .reset_index()
    )

    for suffix in AREAS:
        sum_col = f"soma_nota_{suffix}"
        count_col = f"notas_validas_{suffix}"
        participants_col = f"participantes_{suffix}"
        if sum_col not in result:
            result[sum_col] = pd.NA
        if count_col not in result:
            result[count_col] = pd.NA
        if participants_col not in result:
            result[participants_col] = pd.NA
        result[f"nota_media_{suffix}"] = (
            result[sum_col] / result[count_col].where(result[count_col] > 0)
        )

    suppressed = result["total_inscritos"] < int(min_group_size)
    value_columns = [
        "total_inscritos",
        *[f"participantes_{suffix}" for suffix in AREAS],
        *[f"notas_validas_{suffix}" for suffix in AREAS],
        *[f"nota_media_{suffix}" for suffix in AREAS],
    ]
    result.loc[suppressed, value_columns] = pd.NA

    # O tamanho total do grupo não garante anonimato em cada prova:
    # uma área pode ter poucos participantes/notas válidas dentro de um grupo maior.
    for suffix in AREAS:
        participants = f"participantes_{suffix}"
        valid_scores = f"notas_validas_{suffix}"
        mean_score = f"nota_media_{suffix}"

        participant_count = pd.to_numeric(result[participants], errors="coerce")
        valid_score_count = pd.to_numeric(result[valid_scores], errors="coerce")

        # A contagem de presença e a contagem de notas têm populações elegíveis
        # diferentes; cada métrica deve ser protegida pelo próprio denominador.
        participants_suppressed = (
            participant_count.notna() & participant_count.lt(int(min_group_size))
        )
        # Zero notas válidas não representa uma amostra pequena de notas:
        # informa somente que nenhuma observação elegível entrou na média.
        scores_suppressed = (
            valid_score_count.notna()
            & valid_score_count.gt(0)
            & valid_score_count.lt(int(min_group_size))
        )

        result.loc[participants_suppressed, participants] = pd.NA
        result.loc[scores_suppressed, [valid_scores, mean_score]] = pd.NA

    result["grupo_suprimido"] = suppressed
    return result[OUTPUT_COLUMNS].sort_values(GROUP_COLUMNS).reset_index(drop=True)


def transform_archive(
    zip_path: str | Path,
    output_path: str | Path,
    report_path: str | Path,
    chunksize: int = 200_000,
    min_group_size: int = 5,
    expected_year: int | None = None,
) -> dict:
    """Lê CSV do ZIP em chunks e grava apenas estatísticas agregadas em Parquet."""
    if int(chunksize) < 1:
        raise ValueError("chunksize deve ser um inteiro positivo.")
    if int(min_group_size) < 1:
        raise ValueError("min_group_size deve ser um inteiro positivo.")
    inspection = inspect_archive(zip_path)
    partials: list[pd.DataFrame] = []
    report = {
        "arquivo_csv": inspection["membro_csv"],
        "encoding": inspection["encoding"],
        "delimitador": inspection["delimitador"],
        "colunas_detectadas": inspection["colunas"],
        "linhas_lidas": 0,
        "ufs_nao_identificadas": 0,
        "notas_invalidas_por_area": Counter(),
        "codigos_presenca_nao_mapeados": Counter(),
    }

    with zipfile.ZipFile(zip_path) as archive:
        with archive.open(inspection["membro_csv"]) as file:
            chunks = pd.read_csv(
                file,
                sep=inspection["delimitador"],
                encoding=inspection["encoding"],
                dtype="string",
                chunksize=chunksize,
                low_memory=False,
            )
            for chunk in chunks:
                partial, diagnostics = aggregate_chunk(chunk, inspection["schema"])
                partials.append(partial)
                report["linhas_lidas"] += diagnostics["linhas_lidas"]
                report["ufs_nao_identificadas"] += diagnostics["ufs_nao_identificadas"]
                report["notas_invalidas_por_area"].update(
                    diagnostics["notas_invalidas_por_area"]
                )
                report["codigos_presenca_nao_mapeados"].update(
                    diagnostics["codigos_presenca_nao_mapeados"]
                )

    aggregated = finalize_aggregates(partials, min_group_size=min_group_size)
    years_found = sorted(aggregated["ano"].dropna().unique().tolist())
    if expected_year is not None and years_found != [int(expected_year)]:
        raise ValueError(
            f"Edição solicitada {expected_year}, mas o arquivo contém ano(s) {years_found}."
        )
    report["grupos_agregados"] = int(len(aggregated))
    report["grupos_suprimidos"] = int(aggregated["grupo_suprimido"].sum())
    report["ano"] = years_found
    report["ufs"] = sorted(
        aggregated.loc[aggregated["uf"] != "Não informada", "uf"].dropna().unique().tolist()
    )
    report["observacao"] = (
        "A saída contém apenas agregados, sem identificador individual. "
        "Grupos menores que o limite mínimo têm métricas suprimidas."
    )

    destination = Path(output_path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    aggregated.to_parquet(destination, index=False)
    report_file = Path(report_path)
    report_file.parent.mkdir(parents=True, exist_ok=True)
    report_file.write_text(
        json.dumps(report, ensure_ascii=False, indent=2, default=dict),
        encoding="utf-8",
    )
    return report
