import pytest

from enem_etl.schema import resolve_schema


def test_resolve_schema_recognizes_inep_columns():
    schema = resolve_schema(
        [
            "NU_ANO",
            "SG_UF_PROVA",
            "TP_SEXO",
            "TP_FAIXA_ETARIA",
            "TP_PRESENCA_CN",
            "NU_NOTA_CN",
        ]
    )
    assert schema["ano"] == "NU_ANO"
    assert schema["uf"] == "SG_UF_PROVA"
    assert schema["areas"]["cn"]["presenca"] == "TP_PRESENCA_CN"
    assert schema["areas"]["cn"]["nota"] == "NU_NOTA_CN"


def test_resolve_schema_accepts_numeric_uf_code_alias():
    schema = resolve_schema(["ANO", "CO_UF_PROVA", "NU_NOTA_MT"])
    assert schema["ano"] == "ANO"
    assert schema["uf"] == "CO_UF_PROVA"
    assert schema["areas"]["mt"]["nota"] == "NU_NOTA_MT"


def test_resolve_schema_rejects_missing_uf():
    with pytest.raises(ValueError, match="Campo de UF"):
        resolve_schema(["NU_ANO", "NU_NOTA_CN"])


def test_resolve_schema_rejects_missing_scores_and_presence():
    with pytest.raises(ValueError, match="Nenhuma coluna"):
        resolve_schema(["NU_ANO", "SG_UF_PROVA", "TP_SEXO"])
