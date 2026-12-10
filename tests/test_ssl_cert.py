from __future__ import annotations

import os
from pathlib import Path

import pytest

from app.utils import ssl_cert


@pytest.fixture
def bundle(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    path = tmp_path / "cacert.pem"
    path.write_text("-----BEGIN CERTIFICATE-----\n", encoding="utf-8")
    monkeypatch.setattr(ssl_cert, "certifi_bundle", lambda: str(path))
    for variable in ssl_cert._ENV_VARS:
        monkeypatch.delenv(variable, raising=False)
    return path


def test_configure_ssl_apunta_todas_las_variables(bundle: Path) -> None:
    assert ssl_cert.configure_ssl_certificates() == str(bundle)
    for variable in ssl_cert._ENV_VARS:
        assert os.environ[variable] == str(bundle)


def test_configure_ssl_respeta_una_ruta_valida(
    bundle: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    custom = tmp_path / "personal.pem"
    custom.write_text("certificado", encoding="utf-8")
    monkeypatch.setenv("SSL_CERT_FILE", str(custom))

    ssl_cert.configure_ssl_certificates()

    assert os.environ["SSL_CERT_FILE"] == str(custom)
    assert os.environ["REQUESTS_CA_BUNDLE"] == str(bundle)


def test_configure_ssl_corrige_una_ruta_rota(
    bundle: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SSL_CERT_FILE", str(tmp_path / "no-existe.pem"))

    ssl_cert.configure_ssl_certificates()

    assert os.environ["SSL_CERT_FILE"] == str(bundle)


def test_sin_certifi_no_cambia_nada(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ssl_cert, "certifi_bundle", lambda: None)
    for variable in ssl_cert._ENV_VARS:
        monkeypatch.delenv(variable, raising=False)

    assert ssl_cert.configure_ssl_certificates() is None
    for variable in ssl_cert._ENV_VARS:
        assert variable not in os.environ
