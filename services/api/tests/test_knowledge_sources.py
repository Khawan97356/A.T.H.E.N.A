import pytest

from app.services.knowledge.sources import create_knowledge_source


def test_create_knowledge_source():
    source = create_knowledge_source(
        title="Documentation Python",
        url="https://docs.python.org/3/",
        source_type="documentation",
    )

    assert source.title == "Documentation Python"
    assert source.source_type == "documentation"
    assert source.retrieved_at.tzinfo is not None


def test_source_requires_title():
    with pytest.raises(ValueError):
        create_knowledge_source(
            title="",
            url="https://example.org",
        )


def test_source_rejects_invalid_url():
    with pytest.raises(ValueError):
        create_knowledge_source(
            title="Source",
            url="not-a-url",
        )


def test_source_rejects_unknown_type():
    with pytest.raises(ValueError):
        create_knowledge_source(
            title="Source",
            url="https://example.org",
            source_type="unknown",
        )
        