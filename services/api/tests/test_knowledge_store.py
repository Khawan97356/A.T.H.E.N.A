import pytest

from app.services.knowledge.knowledge_store import KnowledgeStore
from app.services.knowledge.verification import VerificationStatus


def test_add_knowledge():
    store = KnowledgeStore()

    record = store.add(
        "ATHENA utilise Python.",
        VerificationStatus.SUPPORTED,
    )

    assert record.claim == "ATHENA utilise Python."
    assert record.status == VerificationStatus.SUPPORTED
    assert len(record.revisions) == 1


def test_get_knowledge():
    store = KnowledgeStore()

    record = store.add(
        "ATHENA utilise PostgreSQL.",
        VerificationStatus.SUPPORTED,
    )

    assert store.get(record.id) is record


def test_revise_knowledge_preserves_history():
    store = KnowledgeStore()

    record = store.add(
        "ATHENA utilise Qwen.",
        VerificationStatus.INSUFFICIENT,
    )

    store.revise(
        record.id,
        "ATHENA utilise Qwen localement.",
        VerificationStatus.SUPPORTED,
    )

    assert record.claim == "ATHENA utilise Qwen localement."
    assert len(record.revisions) == 2
    assert record.revisions[0].claim == "ATHENA utilise Qwen."


def test_unknown_knowledge_rejected():
    store = KnowledgeStore()

    with pytest.raises(KeyError):
        store.revise(
            "unknown",
            "Nouvelle affirmation",
            VerificationStatus.SUPPORTED,
        )


def test_empty_knowledge_rejected():
    store = KnowledgeStore()

    with pytest.raises(ValueError):
        store.add(
            "",
            VerificationStatus.INSUFFICIENT,
        )


def test_list_all_knowledge():
    store = KnowledgeStore()

    store.add(
        "ATHENA utilise Python.",
        VerificationStatus.SUPPORTED,
    )

    store.add(
        "ATHENA utilise PostgreSQL.",
        VerificationStatus.SUPPORTED,
    )

    assert len(store.list_all()) == 2