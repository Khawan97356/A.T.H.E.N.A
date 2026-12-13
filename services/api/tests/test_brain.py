"""Tests de brain.py.

Le simple import ci-dessous est le test de non-régression du bug du commit
d7d21db : un appel au niveau module levait NameError au démarrage.
"""

import app.services.brain as brain


def test_remember_enregistre_les_souvenirs(monkeypatch):
    saved = {}

    monkeypatch.setattr(
        brain,
        "extract_memories_with_llm",
        lambda message: {"user_name": "Khawan"},
    )
    monkeypatch.setattr(
        brain,
        "save_memories",
        lambda memories: saved.update(memories),
    )

    assert brain.remember("Je m'appelle Khawan") == {"user_name": "Khawan"}
    assert saved == {"user_name": "Khawan"}


def test_remember_sans_souvenir_n_ecrit_pas(monkeypatch):
    def _boom(memories):
        raise AssertionError("save_memories ne doit pas être appelée")

    monkeypatch.setattr(brain, "extract_memories_with_llm", lambda message: {})
    monkeypatch.setattr(brain, "save_memories", _boom)

    assert brain.remember("Quel temps fait-il ?") == {}


def test_remember_ne_leve_pas_si_la_base_echoue(monkeypatch):
    def _boom(memories):
        raise RuntimeError("postgres down")

    monkeypatch.setattr(
        brain,
        "extract_memories_with_llm",
        lambda message: {"user_name": "Khawan"},
    )
    monkeypatch.setattr(brain, "save_memories", _boom)

    assert brain.remember("Je m'appelle Khawan") == {}
