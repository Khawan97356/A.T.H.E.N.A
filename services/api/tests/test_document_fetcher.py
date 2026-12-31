"""Tests de lecture sécurisée des documents locaux ATHENA."""

from pathlib import Path

import pytest

import hashlib

from app.services.knowledge.document_fetcher import (
    fetch_local_document,
)

from app.services.knowledge.document_fetcher import (
    FetchedDocument,
    calculate_document_hash,
    verify_document_excerpt,
)


def test_fetch_local_document(tmp_path: Path):
    document = tmp_path / "knowledge.txt"
    document.write_text(
        "ATHENA utilise Python et FastAPI.",
        encoding="utf-8",
    )

    result = fetch_local_document(
        str(document),
        allowed_directory=str(tmp_path),
    )

    assert result.content == "ATHENA utilise Python et FastAPI."
    assert result.path == str(document.resolve())


def test_reject_document_outside_allowed_directory(tmp_path: Path):
    allowed = tmp_path / "allowed"
    allowed.mkdir()

    outside = tmp_path / "outside.txt"
    outside.write_text("Information privée.", encoding="utf-8")

    with pytest.raises(PermissionError):
        fetch_local_document(
            str(outside),
            allowed_directory=str(allowed),
        )


def test_reject_unsupported_extension(tmp_path: Path):
    document = tmp_path / "script.py"
    document.write_text("print('test')", encoding="utf-8")

    with pytest.raises(ValueError):
        fetch_local_document(
            str(document),
            allowed_directory=str(tmp_path),
        )


def test_reject_missing_document(tmp_path: Path):
    with pytest.raises(FileNotFoundError):
        fetch_local_document(
            str(tmp_path / "missing.txt"),
            allowed_directory=str(tmp_path),
        )


def test_reject_empty_path(tmp_path: Path):
    with pytest.raises(ValueError):
        fetch_local_document(
            "",
            allowed_directory=str(tmp_path),
        )



def _normalize_text(text: str) -> str:
    """Ignore la casse et les différences d'espacement."""

    return " ".join(text.split()).casefold()


def verify_document_excerpt(
    document: FetchedDocument,
    excerpt: str,
) -> bool:
    """Vérifie qu'un extrait figure dans le document."""

    normalized_excerpt = _normalize_text(excerpt)

    if not normalized_excerpt:
        return False

    return normalized_excerpt in _normalize_text(document.content)


def test_document_is_not_modified(tmp_path: Path):
    document = tmp_path / "knowledge.md"
    original = "# ATHENA\nMémoire locale."

    document.write_text(original, encoding="utf-8")

    fetch_local_document(
        str(document),
        allowed_directory=str(tmp_path),
    )

    assert document.read_text(encoding="utf-8") == original

def test_document_hash_is_deterministic():
    first = calculate_document_hash("ATHENA utilise Python.")
    second = calculate_document_hash("ATHENA utilise Python.")

    assert first == second
    assert len(first) == 64


def test_document_hash_changes_with_content():
    first = calculate_document_hash("ATHENA utilise Python.")
    second = calculate_document_hash("ATHENA utilise Rust.")

    assert first != second


def test_verify_existing_excerpt():
    document = FetchedDocument(
        path="test.txt",
        content="ATHENA utilise Python et FastAPI.",
        size=32,
    )

    assert verify_document_excerpt(
        document,
        "python et fastapi",
    )


def test_reject_missing_excerpt():
    document = FetchedDocument(
        path="test.txt",
        content="ATHENA utilise Python.",
        size=22,
    )

    assert not verify_document_excerpt(
        document,
        "ATHENA utilise Java",
    )


def test_reject_empty_excerpt():
    document = FetchedDocument(
        path="test.txt",
        content="ATHENA utilise Python.",
        size=22,
    )

    assert not verify_document_excerpt(document, "")