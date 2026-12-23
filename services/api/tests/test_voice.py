"""Tests de l'interaction vocale locale."""

from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services import main as main_module
from app.services import voice
from app.services.voice import (
    VoiceDisabledError,
    VoiceUnavailableError,
    get_voice_status,
    is_voice_enabled,
    synthesize_speech,
    transcribe_audio,
)

client = TestClient(app, headers={"Authorization": "Bearer athena-test-token-local",})


@pytest.mark.parametrize("value", ["1", "true", "TRUE", " yes ", "on"])
def test_voice_enabled_accepts_truthy_values(monkeypatch, value):
    monkeypatch.setenv("ATHENA_VOICE_ENABLED", value)
    assert is_voice_enabled() is True


@pytest.mark.parametrize("value", ["", "0", "false", "no", "off"])
def test_voice_disabled_by_default(monkeypatch, value):
    monkeypatch.setenv("ATHENA_VOICE_ENABLED", value)
    assert is_voice_enabled() is False


def test_status_vide_par_defaut():
    status = get_voice_status()

    assert status["enabled"] is False
    assert status["recognition"]["model"]
    assert status["synthesis"]["rate"] == 170


def test_transcription_refusee_si_voix_desactivee(monkeypatch):
    monkeypatch.delenv("ATHENA_VOICE_ENABLED", raising=False)

    with pytest.raises(VoiceDisabledError):
        transcribe_audio(b"abc", model=object())


def test_transcription_audio_vide_refuse(monkeypatch):
    monkeypatch.setenv("ATHENA_VOICE_ENABLED", "true")

    with pytest.raises(ValueError, match="vide"):
        transcribe_audio(b"", model=object())


def test_transcription_audio_trop_gros_refuse(monkeypatch):
    monkeypatch.setenv("ATHENA_VOICE_ENABLED", "true")

    with pytest.raises(ValueError, match="volumineux"):
        transcribe_audio(b"x" * (voice.MAX_AUDIO_BYTES + 1), model=object())


def test_transcription_avec_modele_simule(monkeypatch):
    monkeypatch.setenv("ATHENA_VOICE_ENABLED", "true")

    received = {}

    class FakeModel:
        def transcribe(self, path, language):
            received["path"] = path
            received["language"] = language
            return (
                iter(
                    [
                        SimpleNamespace(text=" Bonjour ATHENA. "),
                        SimpleNamespace(text=" Comment vas-tu ? "),
                        SimpleNamespace(text="   "),
                    ]
                ),
                SimpleNamespace(language="fr", duration=1.5),
            )

    result = transcribe_audio(b"audio", filename="voix.webm", model=FakeModel())

    assert result["text"] == "Bonjour ATHENA. Comment vas-tu ?"
    assert result["language"] == "fr"
    assert result["duration"] == 1.5
    assert received["path"].endswith("audio.webm")
    assert received["language"] == "fr"


def test_transcription_echec_moteur(monkeypatch):
    monkeypatch.setenv("ATHENA_VOICE_ENABLED", "true")

    class BrokenModel:
        def transcribe(self, path, language):
            raise RuntimeError("modèle cassé")

    with pytest.raises(VoiceUnavailableError):
        transcribe_audio(b"audio", model=BrokenModel())


def test_synthese_refusee_si_voix_desactivee(monkeypatch):
    monkeypatch.delenv("ATHENA_VOICE_ENABLED", raising=False)

    with pytest.raises(VoiceDisabledError):
        synthesize_speech("Bonjour", engine=object())


def test_synthese_texte_vide_refuse(monkeypatch):
    monkeypatch.setenv("ATHENA_VOICE_ENABLED", "true")

    with pytest.raises(ValueError, match="vide"):
        synthesize_speech("   ", engine=object())


def test_synthese_texte_trop_long_refuse(monkeypatch):
    monkeypatch.setenv("ATHENA_VOICE_ENABLED", "true")

    with pytest.raises(ValueError, match="trop long"):
        synthesize_speech("a" * 2001, engine=object())


def test_synthese_avec_moteur_simule(monkeypatch):
    monkeypatch.setenv("ATHENA_VOICE_ENABLED", "true")

    saved = {}

    class FakeEngine:
        def save_to_file(self, text, path):
            saved["text"] = text
            saved["path"] = path

        def runAndWait(self):
            with open(saved["path"], "wb") as handle:
                handle.write(b"RIFF-faux-wav")

    audio = synthesize_speech("  Bonjour Khawan  ", engine=FakeEngine())

    assert audio == b"RIFF-faux-wav"
    assert saved["text"] == "Bonjour Khawan"


def test_synthese_sans_son_echoue(monkeypatch):
    monkeypatch.setenv("ATHENA_VOICE_ENABLED", "true")

    class SilentEngine:
        def save_to_file(self, text, path):
            pass

        def runAndWait(self):
            pass

    with pytest.raises(VoiceUnavailableError):
        synthesize_speech("Bonjour", engine=SilentEngine())


def test_api_voice_status(monkeypatch):
    monkeypatch.setenv("ATHENA_VOICE_ENABLED", "true")
    monkeypatch.setattr(voice, "is_recognition_available", lambda: True)
    monkeypatch.setattr(voice, "is_synthesis_available", lambda: False)

    response = client.get("/voice/status")

    assert response.status_code == 200
    data = response.json()
    assert data["enabled"] is True
    assert data["recognition"]["available"] is True
    assert data["synthesis"]["available"] is False


def test_api_voice_transcribe(monkeypatch):
    monkeypatch.setattr(
        main_module,
        "transcribe_audio",
        lambda audio, filename: {
            "text": "Bonjour ATHENA",
            "language": "fr",
            "duration": 1.0,
        },
    )

    response = client.post(
        "/voice/transcribe",
        files={"file": ("voix.webm", b"audio-bytes", "audio/webm")},
    )

    assert response.status_code == 200
    assert response.json()["text"] == "Bonjour ATHENA"


def test_api_voice_transcribe_voix_desactivee(monkeypatch):
    def refuse(audio, filename):
        raise VoiceDisabledError("désactivée")

    monkeypatch.setattr(main_module, "transcribe_audio", refuse)

    response = client.post(
        "/voice/transcribe",
        files={"file": ("voix.webm", b"audio-bytes", "audio/webm")},
    )

    assert response.status_code == 503


def test_api_voice_transcribe_texte_invalide(monkeypatch):
    def refuse(audio, filename):
        raise ValueError("Le fichier audio est vide.")

    monkeypatch.setattr(main_module, "transcribe_audio", refuse)

    response = client.post(
        "/voice/transcribe",
        files={"file": ("voix.wav", b"", "audio/wav")},
    )

    assert response.status_code == 422


def test_api_voice_speak(monkeypatch):
    monkeypatch.setattr(
        main_module,
        "synthesize_speech",
        lambda text: b"RIFF-faux-wav",
    )

    response = client.post("/voice/speak", json={"text": "Bonjour"})

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("audio/wav")
    assert response.content == b"RIFF-faux-wav"


def test_api_voice_speak_moteur_indisponible(monkeypatch):
    def boom(text):
        raise VoiceUnavailableError("moteur absent")

    monkeypatch.setattr(main_module, "synthesize_speech", boom)

    response = client.post("/voice/speak", json={"text": "Bonjour"})

    assert response.status_code == 503


def test_api_voice_speak_texte_vide():
    response = client.post("/voice/speak", json={"text": ""})

    assert response.status_code == 422
