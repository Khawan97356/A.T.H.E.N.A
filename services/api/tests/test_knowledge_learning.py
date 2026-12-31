from app.services.knowledge.learning import KnowledgeLearningEngine
from app.services.knowledge.sources import create_knowledge_source
from app.services.knowledge.verification import (
    Evidence,
    VerificationStatus,
)


def make_evidence(url: str, supports: bool = True) -> Evidence:
    return Evidence(
        source=create_knowledge_source(
            title="Source de test",
            url=url,
        ),
        supports_claim=supports,
        excerpt="Extrait de test.",
    )


def test_learning_with_insufficient_evidence():
    engine = KnowledgeLearningEngine()

    result = engine.learn(
        "ATHENA utilise Python.",
        [make_evidence("https://example.org/article")],
    )

    assert result.verification.status == VerificationStatus.INSUFFICIENT
    assert result.knowledge.status == VerificationStatus.INSUFFICIENT


def test_learning_with_multiple_sources():
    engine = KnowledgeLearningEngine()

    result = engine.learn(
        "ATHENA utilise PostgreSQL.",
        [
            make_evidence("https://example.org/article"),
            make_evidence("https://example.net/document"),
        ],
    )

    assert result.verification.status == VerificationStatus.SUPPORTED
    assert result.knowledge.status == VerificationStatus.SUPPORTED


def test_learning_with_conflicting_sources():
    engine = KnowledgeLearningEngine()

    result = engine.learn(
        "ATHENA utilise Qwen.",
        [
            make_evidence("https://example.org/article"),
            make_evidence(
                "https://example.net/document",
                supports=False,
            ),
        ],
    )

    assert result.verification.status == VerificationStatus.CONFLICTED


def test_learning_preserves_previous_knowledge():
    engine = KnowledgeLearningEngine()

    first = engine.learn(
        "ATHENA utilise Python.",
        [],
    )

    second = engine.learn(
        "ATHENA utilise FastAPI.",
        [],
    )

    assert first.knowledge.id != second.knowledge.id
    assert len(engine.store.list_all()) == 2


def test_learning_rejects_empty_claim():
    engine = KnowledgeLearningEngine()

    try:
        engine.learn("", [])
    except ValueError:
        pass
    else:
        raise AssertionError("Une affirmation vide doit être rejetée.")