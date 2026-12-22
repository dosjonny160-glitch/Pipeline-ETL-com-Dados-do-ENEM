import pytest

from enem_etl.download import default_source_url, validate_source_url


def test_default_source_url_is_official_inep_domain():
    url = default_source_url(2025)
    assert url == "https://download.inep.gov.br/microdados/microdados_enem_2025.zip"
    validate_source_url(url)


def test_download_rejects_non_official_host():
    with pytest.raises(ValueError, match="domínio oficial"):
        validate_source_url("https://example.com/enem.zip")


def test_download_rejects_non_zip_url():
    with pytest.raises(ValueError, match="arquivo ZIP"):
        validate_source_url("https://download.inep.gov.br/microdados/enem.csv")
