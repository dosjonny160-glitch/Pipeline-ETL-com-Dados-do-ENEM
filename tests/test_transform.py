from pathlib import Path
from zipfile import ZipFile

import pandas as pd
import pytest

from enem_etl.schema import resolve_schema
from enem_etl.transform import (
    aggregate_chunk,
    finalize_aggregates,
    inspect_archive,
    normalize_uf,
)


def sample_microdata():
    return pd.DataFrame(
        {
            "NU_ANO": ["2025", "2025", "2025", "2025"],
            "SG_UF_PROVA": ["CE", "CE", "CE", "SP"],
            "TP_SEXO": ["F", "F", "F", "M"],
            "TP_FAIXA_ETARIA": ["18", "18", "18", "20"],
            "TP_PRESENCA_CN": ["0", "1", "1", "1"],
            "NU_NOTA_CN": ["400", "500", "700", "600"],
            "NU_INSCRICAO": ["A1", "A2", "A3", "A4"],
        }
    )


def test_normalize_uf_accepts_sigla_and_ibge_code():
    assert normalize_uf("CE") == "CE"
    assert normalize_uf("23") == "CE"
    assert normalize_uf("23.0") == "CE"
    assert normalize_uf("99") == "Não informada"


def test_aggregate_chunk_calculates_mean_only_for_present_candidates():
    raw = sample_microdata()
    schema = resolve_schema(raw.columns)
    partial, diagnostics = aggregate_chunk(raw, schema)
    result = finalize_aggregates([partial], min_group_size=1)

    ce = result.loc[result["uf"] == "CE"].iloc[0]
    sp = result.loc[result["uf"] == "SP"].iloc[0]
    assert ce["total_inscritos"] == 3
    assert ce["participantes_cn"] == 2
    assert ce["notas_validas_cn"] == 2
    assert ce["nota_media_cn"] == 600
    assert sp["participantes_cn"] == 1
    assert sp["nota_media_cn"] == 600
    assert "NU_INSCRICAO" not in result.columns
    assert diagnostics["linhas_lidas"] == 4


def test_small_groups_are_suppressed():
    raw = sample_microdata()
    schema = resolve_schema(raw.columns)
    partial, _ = aggregate_chunk(raw, schema)
    result = finalize_aggregates([partial], min_group_size=5)
    assert result["grupo_suprimido"].all()
    assert result["total_inscritos"].isna().all()
    assert result["nota_media_cn"].isna().all()


def test_presence_is_kept_when_score_is_not_in_source():
    raw = pd.DataFrame(
        {
            "NU_ANO": ["2025", "2025"],
            "SG_UF_PROVA": ["CE", "CE"],
            "TP_PRESENCA_CN": ["1", "0"],
        }
    )
    schema = resolve_schema(raw.columns)
    partial, _ = aggregate_chunk(raw, schema)
    result = finalize_aggregates([partial], min_group_size=1)
    assert result.loc[0, "participantes_cn"] == 1
    assert pd.isna(result.loc[0, "notas_validas_cn"])
    assert pd.isna(result.loc[0, "nota_media_cn"])


def test_invalid_scores_are_not_treated_as_valid():
    raw = pd.DataFrame(
        {
            "NU_ANO": ["2025"],
            "SG_UF_PROVA": ["CE"],
            "TP_PRESENCA_CN": ["1"],
            "NU_NOTA_CN": ["1500"],
        }
    )
    schema = resolve_schema(raw.columns)
    partial, diagnostics = aggregate_chunk(raw, schema)
    result = finalize_aggregates([partial], min_group_size=1)
    assert diagnostics["notas_invalidas_por_area"]["cn"] == 1
    assert result.loc[0, "participantes_cn"] == 1
    assert pd.isna(result.loc[0, "notas_validas_cn"])
    assert pd.isna(result.loc[0, "nota_media_cn"])


def test_inspect_archive_finds_microdata_csv(tmp_path: Path):
    zip_path = tmp_path / "enem.zip"
    csv = (
        "NU_ANO;SG_UF_PROVA;TP_PRESENCA_CN;NU_NOTA_CN\n"
        "2025;CE;1;650\n"
    )
    with ZipFile(zip_path, "w") as archive:
        archive.writestr("DADOS/MICRODADOS_ENEM_2025.csv", csv)
    result = inspect_archive(zip_path)
    assert result["membro_csv"] == "DADOS/MICRODADOS_ENEM_2025.csv"
    assert result["delimitador"] == ";"
    assert result["schema"]["uf"] == "SG_UF_PROVA"


def test_inspect_archive_rejects_ambiguous_csvs(tmp_path: Path):
    zip_path = tmp_path / "multiple.zip"
    with ZipFile(zip_path, "w") as archive:
        archive.writestr("DADOS/MICRODADOS_ENEM_2025_A.csv", "a;b\n1;2\n")
        archive.writestr("DADOS/MICRODADOS_ENEM_2025_B.csv", "a;b\n1;2\n")
    with pytest.raises(ValueError, match="identificar unicamente"):
        inspect_archive(zip_path)


def test_unknown_presence_code_is_rejected_instead_of_counted_as_absent():
    raw = pd.DataFrame(
        {
            "NU_ANO": ["2025"],
            "SG_UF_PROVA": ["CE"],
            "TP_PRESENCA_CN": ["3"],
            "NU_NOTA_CN": ["600"],
        }
    )
    schema = resolve_schema(raw.columns)
    with pytest.raises(ValueError, match="Códigos de presença não reconhecidos"):
        aggregate_chunk(raw, schema)


def test_minimum_group_size_must_be_positive():
    raw = sample_microdata()
    schema = resolve_schema(raw.columns)
    partial, _ = aggregate_chunk(raw, schema)
    with pytest.raises(ValueError, match="inteiro positivo"):
        finalize_aggregates([partial], min_group_size=0)


def test_area_metrics_are_suppressed_when_few_candidates_have_valid_scores():
    raw = pd.DataFrame(
        {
            "NU_ANO": ["2025"] * 20,
            "SG_UF_PROVA": ["CE"] * 20,
            "TP_SEXO": ["F"] * 20,
            "TP_FAIXA_ETARIA": ["18"] * 20,
            "TP_PRESENCA_CN": ["1"] + ["0"] * 19,
            "NU_NOTA_CN": ["700"] + [""] * 19,
        }
    )
    schema = resolve_schema(raw.columns)
    partial, _ = aggregate_chunk(raw, schema)
    result = finalize_aggregates([partial], min_group_size=20)

    assert result.loc[0, "total_inscritos"] == 20
    assert not result.loc[0, "grupo_suprimido"]
    assert pd.isna(result.loc[0, "participantes_cn"])
    assert pd.isna(result.loc[0, "notas_validas_cn"])
    assert pd.isna(result.loc[0, "nota_media_cn"])
