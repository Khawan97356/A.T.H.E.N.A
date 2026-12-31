"""Tests unitaires de la détection de dérive documentaire."""

from app.services.knowledge.document_fetcher import calculate_document_hash
from app.services.knowledge.drift import detect_document_drift


def test_detect_drift_unchanged_document(tmp_path):
    doc = tmp_path / "note.md"
    content = "ATHENA utilise Python et FastAPI."
    doc.write_text(content, encoding="utf-8")
    recorded = calculate_document_hash(content)

    report = detect_document_drift(
        str(doc),
        allowed_directory=str(tmp_path),
        recorded_sha256=recorded,
        excerpt="Python et FastAPI",
    )

    assert report.has_drifted is False
    assert report.current_sha256 == recorded
    assert report.excerpt_present is True


def test_detect_drift_modified_document(tmp_path):
    doc = tmp_path / "note.md"
    original = "Version initiale du document."
    doc.write_text(original, encoding="utf-8")
    recorded = calculate_document_hash(original)

    doc.write_text("Nouvelle version modifiée.", encoding="utf-8")

    report = detect_document_drift(
        str(doc),
        allowed_directory=str(tmp_path),
        recorded_sha256=recorded,
        excerpt="Version initiale",
    )

    assert report.has_drifted is True
    assert report.current_sha256 != recorded
    assert report.excerpt_present is False


def test_detect_drift_without_recorded_hash(tmp_path):
    doc = tmp_path / "note.txt"
    content = "Contenu sans empreinte préalable."
    doc.write_text(content, encoding="utf-8")

    report = detect_document_drift(
        str(doc),
        allowed_directory=str(tmp_path),
    )

    assert report.has_drifted is False
    assert report.recorded_sha256 is None
    assert report.current_sha256 == calculate_document_hash(content)
    assert report.excerpt_present is None
