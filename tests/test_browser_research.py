from __future__ import annotations

import json

import pytest

from estudiante.browser_research import extract_urls, normalize_urls, validate_public_url
from estudiante.tasks import run_task


def test_url_extraction_and_public_network_policy():
    urls = extract_urls("Investiga https://example.com y www.iana.org. Repite https://example.com.")
    assert urls == ["https://example.com", "https://www.iana.org"]
    assert normalize_urls([], "Abre https://example.com", limit=1) == ["https://example.com"]
    with pytest.raises(ValueError):
        normalize_urls(["file:///etc/passwd"])
    with pytest.raises(ValueError):
        validate_public_url("http://127.0.0.1:8000")
    with pytest.raises(ValueError):
        validate_public_url("http://169.254.169.254/latest/meta-data")


def test_playwright_reads_real_page_and_writes_verifiable_evidence(tmp_path, local_site):
    result = run_task(
        "T13",
        variant=1,
        workspace=tmp_path,
        instruction="Investiga Playwright y extrae evidencia de la primera fuente.",
        urls=[local_site],
        allow_private=True,
    )
    assert result.passed, result.exception or result.checks
    assert result.metrics["pages"] == 1
    assert result.metrics["browser"]
    assert result.metrics["llm_used"] is False
    evidence = json.loads((tmp_path / "T13_v1" / "research.json").read_text(encoding="utf-8"))
    assert evidence["engine"] == "playwright-chromium"
    assert evidence["pages"][0]["title"] == "Primera fuente de prueba"
    assert any("Playwright" in excerpt["text"] for excerpt in evidence["pages"][0]["excerpts"])
    assert (tmp_path / "T13_v1" / "page_001.png").stat().st_size > 1000


def test_playwright_can_contrast_two_sources_in_variant_two(tmp_path, local_site):
    result = run_task(
        "T13",
        variant=2,
        workspace=tmp_path,
        instruction="Contrasta dos fuentes sobre evidencia.",
        urls=[local_site, local_site + "/second"],
        allow_private=True,
    )
    assert result.passed, result.exception or result.checks
    assert result.metrics["pages"] == 2
    assert result.metrics["loaded_pages"] == 2
