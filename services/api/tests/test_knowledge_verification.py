"""Tests du moteur de vérification des connaissances."""

import pytest

from app.services.knowledge.sources import create_knowledge_source

from app.services.knowledge.verification import (
    Evidence,
    VerificationStatus,
    verify_knowledge,
)


def make_evidence(
    url: str,
    supports: bool = True,
    excerpt: str = "Extrait de preuve.",
) -> Evidence:
    source = create_knowledge_source(
        title="Source de test",
        url=url,
    )

    return Evidence(
        source=source,
        supports_claim=supports,
        excerpt=excerpt,
    )


def test_insufficient_evidence():
    result = verify_knowledge(
        "ATHENA utilise Python.",
        [
            make_evidence("https://example.org/article"),
        ],
    )

    assert result.status == VerificationStatus.INSUFFICIENT
    assert result.supporting_sources == 1


def test_multiple_sources_support_claim():
    result = verify_knowledge(
        "ATHENA utilise Python.",
        [
            make_evidence("https://example.org/article"),
            make_evidence("https://example.net/document"),
        ],
    )

    assert result.status == VerificationStatus.SUPPORTED
    assert result.supporting_sources == 2


def test_duplicate_source_not_counted_twice():
    result = verify_knowledge(
        "ATHENA utilise Python.",
        [
            make_evidence("https://example.org/article"),
            make_evidence("https://example.org/article"),
        ],
    )

    assert result.status == VerificationStatus.INSUFFICIENT
    assert result.supporting_sources == 1


def test_conflicting_evidence():
    result = verify_knowledge(
        "ATHENA utilise Python.",
        [
            make_evidence("https://example.org/article"),
            make_evidence(
                "https://example.net/document",
                supports=False,
            ),
        ],
    )

    assert result.status == VerificationStatus.CONFLICTED
    assert result.contradicting_sources == 1


def test_conflict_has_priority_over_support():
    result = verify_knowledge(
        "ATHENA utilise Python.",
        [
            make_evidence("https://example.org/article"),
            make_evidence("https://example.net/document"),
            make_evidence(
                "https://example.com/report",
                supports=False,
            ),
        ],
    )

    assert result.status == VerificationStatus.CONFLICTED


def test_empty_claim_rejected():
    with pytest.raises(ValueError):
        verify_knowledge("   ", [])


def test_invalid_min_sources_rejected():
    with pytest.raises(ValueError):
        verify_knowledge(
            "Une affirmation",
            [],
            min_sources=0,
        )


def test_empty_excerpt_not_counted():
    result = verify_knowledge(
        "Une affirmation",
        [
            make_evidence(
                "https://example.org/article",
                excerpt="",
            ),
        ],
    )

    assert result.supporting_sources == 0
    assert result.status == VerificationStatus.INSUFFICIENT


def test_evidence_preserved():
    evidences = [
        make_evidence("https://example.org/article"),
    ]

    original = list(evidences)

    verify_knowledge("Une affirmation", evidences)

    assert evidences == original


def test_custom_minimum_sources():
    result = verify_knowledge(
        "Une affirmation",
        [
            make_evidence("https://example.org/article"),
        ],
        min_sources=1,
    )

    assert result.status == VerificationStatus.SUPPORTED
    