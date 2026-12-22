"""Download verificável dos pacotes oficiais de microdados do Inep."""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
import zipfile
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

import requests

DEFAULT_URLS = {
    2025: "https://download.inep.gov.br/microdados/microdados_enem_2025.zip",
}


def default_source_url(year: int) -> str:
    try:
        return DEFAULT_URLS[int(year)]
    except KeyError as exc:
        raise ValueError(
            f"Não há URL padrão validada para a edição {year}. "
            "Informe ENEM_SOURCE_URL após confirmar o link no portal do Inep."
        ) from exc


def validate_source_url(url: str) -> None:
    host = (urlparse(url).hostname or "").lower()
    if host not in {"download.inep.gov.br", "www.gov.br", "gov.br"}:
        raise ValueError(
            "A URL de origem deve pertencer ao domínio oficial do Inep/Gov.br."
        )
    if not url.lower().endswith(".zip"):
        raise ValueError("O pacote de microdados deve ser um arquivo ZIP.")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for block in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def download_dataset(
    year: int,
    destination_dir: str | Path,
    source_url: str | None = None,
    timeout: int = 120,
) -> dict:
    """Baixa em streaming, valida estrutura ZIP e registra manifesto/hashes."""
    url = source_url or default_source_url(year)
    validate_source_url(url)
    destination = Path(destination_dir)
    destination.mkdir(parents=True, exist_ok=True)
    final_path = destination / f"microdados_enem_{int(year)}.zip"

    with tempfile.NamedTemporaryFile(
        mode="wb", prefix=f"enem_{year}_", suffix=".part", dir=destination, delete=False
    ) as temporary:
        temp_path = Path(temporary.name)
        try:
            session = requests.Session()
            retries = Retry(
                total=7,
                connect=7,
                read=4,
                backoff_factor=3,
                status_forcelist=(429, 500, 502, 503, 504),
                allowed_methods=frozenset({"GET"}),
                respect_retry_after_header=True,
            )
            session.mount("https://", HTTPAdapter(max_retries=retries))
            headers = {
                "User-Agent": (
                    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
                ),
                "Accept": "application/zip,application/octet-stream,*/*",
                "Referer": "https://www.gov.br/inep/pt-br/acesso-a-informacao/dados-abertos/microdados/enem",
            }
            with session.get(
                url,
                stream=True,
                timeout=(45, timeout),
                headers=headers,
            ) as response:
                response.raise_for_status()
                final_host = (urlparse(response.url).hostname or "").lower()
                if final_host not in {"download.inep.gov.br", "www.gov.br", "gov.br"}:
                    raise ValueError(
                        f"O redirecionamento saiu do domínio oficial permitido: {final_host}"
                    )
                content_type = response.headers.get("Content-Type", "")
                if "text/html" in content_type.lower():
                    raise ValueError("A URL retornou HTML em vez do pacote ZIP.")
                bytes_downloaded = 0
                for block in response.iter_content(chunk_size=1024 * 1024):
                    if block:
                        temporary.write(block)
                        bytes_downloaded += len(block)
            temporary.flush()
            os.fsync(temporary.fileno())
        except Exception:
            temp_path.unlink(missing_ok=True)
            raise

    if bytes_downloaded < 1000:
        temp_path.unlink(missing_ok=True)
        raise ValueError("Download muito pequeno para ser um pacote de microdados válido.")

    try:
        with zipfile.ZipFile(temp_path) as archive:
            corrupt_member = archive.testzip()
            if corrupt_member is not None:
                raise ValueError(f"Arquivo ZIP corrompido no membro {corrupt_member}.")
            csv_members = [
                item.filename for item in archive.infolist()
                if item.filename.lower().endswith(".csv")
            ]
            if not csv_members:
                raise ValueError("O ZIP oficial não contém nenhum arquivo CSV.")
    except Exception:
        temp_path.unlink(missing_ok=True)
        raise

    temp_path.replace(final_path)
    manifesto = {
        "ano": int(year),
        "url_origem": url,
        "arquivo": final_path.name,
        "tamanho_bytes": int(final_path.stat().st_size),
        "sha256": sha256_file(final_path),
        "arquivos_csv_no_zip": csv_members,
        "coletado_em_utc": datetime.now(timezone.utc).isoformat(),
    }
    (destination / f"manifesto_download_{year}.json").write_text(
        json.dumps(manifesto, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return manifesto
