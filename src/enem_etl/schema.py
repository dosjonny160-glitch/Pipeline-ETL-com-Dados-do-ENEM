"""Descoberta e validação de colunas do arquivo de microdados."""
from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable

UF_CODES = {
    "11": "RO", "12": "AC", "13": "AM", "14": "RR", "15": "PA", "16": "AP",
    "17": "TO", "21": "MA", "22": "PI", "23": "CE", "24": "RN", "25": "PB",
    "26": "PE", "27": "AL", "28": "SE", "29": "BA", "31": "MG", "32": "ES",
    "33": "RJ", "35": "SP", "41": "PR", "42": "SC", "43": "RS", "50": "MS",
    "51": "MT", "52": "GO", "53": "DF",
}
AREAS = {
    "cn": "Ciências da Natureza",
    "ch": "Ciências Humanas",
    "lc": "Linguagens",
    "mt": "Matemática",
    "redacao": "Redação",
}
ALIASES = {
    "ano": ["NU_ANO", "NU_ANO_ENEM", "ANO", "ANO_ENEM"],
    "uf": ["SG_UF_PROVA", "CO_UF_PROVA", "UF_PROVA"],
    "sexo": ["TP_SEXO", "SEXO"],
    "faixa_etaria": ["TP_FAIXA_ETARIA", "FAIXA_ETARIA"],
    "cor_raca": ["TP_COR_RACA", "COR_RACA"],
    "tipo_escola": ["TP_ESCOLA", "TIPO_ESCOLA"],
    "situacao_conclusao": ["TP_ST_CONCLUSAO", "TP_SITUACAO_CONCLUSAO"],
}


def normalize_column_name(value: object) -> str:
    text = unicodedata.normalize("NFKD", str(value))
    text = "".join(char for char in text if not unicodedata.combining(char))
    return re.sub(r"[^A-Z0-9]", "", text.upper())


def resolve_schema(columns: Iterable[str]) -> dict:
    """Mapeia nomes conhecidos; falha se edição não tiver campos mínimos."""
    original = {normalize_column_name(col): str(col) for col in columns}
    result: dict[str, str | None] = {}

    for canonical, aliases in ALIASES.items():
        result[canonical] = next(
            (original[normalize_column_name(alias)] for alias in aliases
             if normalize_column_name(alias) in original),
            None,
        )

    if result["ano"] is None:
        raise ValueError(
            f"Campo de ano não encontrado. Campos recebidos: {list(columns)}"
        )
    if result["uf"] is None:
        raise ValueError(
            f"Campo de UF não encontrado. Campos recebidos: {list(columns)}"
        )

    areas: dict[str, dict[str, str | None]] = {}
    for suffix, label in AREAS.items():
        score = next(
            (original[normalize_column_name(name)] for name in (f"NU_NOTA_{suffix.upper()}", f"NOTA_{suffix.upper()}")
             if normalize_column_name(name) in original),
            None,
        )
        presence = next(
            (original[normalize_column_name(name)] for name in (f"TP_PRESENCA_{suffix.upper()}", f"PRESENCA_{suffix.upper()}")
             if normalize_column_name(name) in original),
            None,
        )
        areas[suffix] = {"nome": label, "nota": score, "presenca": presence}

    if not any(area["nota"] or area["presenca"] for area in areas.values()):
        raise ValueError(
            "Nenhuma coluna de nota ou presença das áreas do ENEM foi encontrada. "
            "Revise o dicionário/Leia-me da edição e a lista de colunas."
        )

    result["areas"] = areas
    result["colunas_disponiveis"] = list(columns)
    return result
