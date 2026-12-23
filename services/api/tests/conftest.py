import pytest


@pytest.fixture
def sample_memories():
    return {
        "user_name": "Khawan",
        "project_name": "ATHENA",
        "preferred_language": "français",
        "location": "Kourou",
    }


@pytest.fixture
def sample_conversations():
    return [
        (
            "Bonjour ATHENA",
            "Bonjour Khawan !",
        ),
        (
            "Quel est mon projet ?",
            "Ton projet est ATHENA.",
        ),
    ]


@pytest.fixture
def sample_vector():
    return [0.01] * 768


@pytest.fixture(autouse=True)
def configure_test_auth(monkeypatch):
    monkeypatch.setenv("ATHENA_API_TOKEN", "athena-test-token-local",)