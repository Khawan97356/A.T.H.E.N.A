"""Interaction vocale locale : reconnaissance (faster-whisper) et synthèse (pyttsx3)."""

import importlib.util
import logging
import os
import tempfile
import threading
from pathlib import Path

logger = logging.getLogger(__name__)

TRUE_VALUES = {"1", "true", "yes", "on"}

WHISPER_MODEL = "base"
DEFAULT_SPEECH_RATE = 170
DEFAULT_LANGUAGE = "fr"
MAX_AUDIO_BYTES = 10 * 1024 * 1024
MAX_SPEECH_CHARS = 2000
ALLOWED_AUDIO_SUFFIXES = {
    ".wav",
    ".webm",
    ".ogg",
    ".opus",
    ".mp3",
    ".m4a",
    ".flac",
}

_whisper_model = None
_whisper_model_name: str | None = None
_whisper_lock = threading.Lock()


class VoiceDisabledError(Exception):
    """La voix est désactivée par configuration."""


class VoiceUnavailableError(Exception):
    """Un moteur de voix local est absent ou en échec."""


def is_voice_enabled() -> bool:
    """La voix est active seulement si ATHENA_VOICE_ENABLED vaut true."""

    return (
        os.getenv("ATHENA_VOICE_ENABLED", "").strip().lower()
        in TRUE_VALUES
    )


def get_voice_language() -> str:
    return os.getenv("ATHENA_VOICE_LANGUAGE", DEFAULT_LANGUAGE).strip() or DEFAULT_LANGUAGE


def get_speech_rate() -> int:
    raw = os.getenv("ATHENA_VOICE_RATE", str(DEFAULT_SPEECH_RATE))
    try:
        value = int(raw)
    except ValueError:
        return DEFAULT_SPEECH_RATE
    return max(80, min(value, 300))


def get_whisper_model_name() -> str:
    return os.getenv("ATHENA_WHISPER_MODEL", WHISPER_MODEL).strip() or WHISPER_MODEL


def is_recognition_available() -> bool:
    return importlib.util.find_spec("faster_whisper") is not None


def is_synthesis_available() -> bool:
    return importlib.util.find_spec("pyttsx3") is not None


def get_voice_status() -> dict:
    """Décrit l'état de la voix sans charger les modèles."""

    return {
        "enabled": is_voice_enabled(),
        "recognition": {
            "available": is_recognition_available(),
            "model": get_whisper_model_name(),
        },
        "synthesis": {
            "available": is_synthesis_available(),
            "rate": get_speech_rate(),
            "language": get_voice_language(),
        },
    }


def _load_whisper_model():
    """Charge le modèle Whisper une seule fois (CPU, int8)."""

    global _whisper_model, _whisper_model_name

    name = get_whisper_model_name()

    with _whisper_lock:
        if _whisper_model is None or _whisper_model_name != name:
            try:
                from faster_whisper import WhisperModel
            except ImportError as error:
                raise VoiceUnavailableError(
                    "Reconnaissance vocale indisponible : installe faster-whisper."
                ) from error

            try:
                _whisper_model = WhisperModel(
                    name,
                    device="cpu",
                    compute_type="int8",
                )
            except Exception as error:
                logger.warning("Chargement du modèle Whisper impossible", exc_info=True)
                raise VoiceUnavailableError(
                    "Impossible de charger le modèle de reconnaissance vocale."
                ) from error

            _whisper_model_name = name

        return _whisper_model


def transcribe_audio(
    audio_bytes: bytes,
    filename: str = "audio.wav",
    model=None,
) -> dict:
    """Transcrit un fichier audio local en texte (français par défaut)."""

    if not is_voice_enabled():
        raise VoiceDisabledError(
            "Interaction vocale désactivée (ATHENA_VOICE_ENABLED=true pour l'activer)."
        )

    if not isinstance(audio_bytes, (bytes, bytearray)) or not audio_bytes:
        raise ValueError("Le fichier audio est vide.")

    if len(audio_bytes) > MAX_AUDIO_BYTES:
        raise ValueError(
            f"Fichier audio trop volumineux (maximum {MAX_AUDIO_BYTES // (1024 * 1024)} Mo)."
        )

    suffix = Path(filename or "").suffix.lower()
    if suffix not in ALLOWED_AUDIO_SUFFIXES:
        suffix = ".wav"

    whisper_model = model if model is not None else _load_whisper_model()
    language = get_voice_language()

    with tempfile.TemporaryDirectory() as tmp_dir:
        audio_path = Path(tmp_dir) / f"audio{suffix}"
        audio_path.write_bytes(bytes(audio_bytes))

        try:
            segments, info = whisper_model.transcribe(
                str(audio_path),
                language=language,
            )
            text = " ".join(
                segment.text.strip()
                for segment in segments
                if getattr(segment, "text", "").strip()
            )
        except VoiceUnavailableError:
            raise
        except Exception as error:
            logger.warning("Transcription vocale impossible", exc_info=True)
            raise VoiceUnavailableError(
                "La transcription vocale a échoué."
            ) from error

    return {
        "text": text,
        "language": getattr(info, "language", language),
        "duration": getattr(info, "duration", None),
    }


def _load_tts_engine():
    """Initialise le moteur de synthèse vocale local (pyttsx3)."""

    try:
        import pyttsx3
    except ImportError as error:
        raise VoiceUnavailableError(
            "Synthèse vocale indisponible : installe pyttsx3 (et espeak-ng sous Linux)."
        ) from error

    try:
        engine = pyttsx3.init()
        engine.setProperty("rate", get_speech_rate())

        voice_name = os.getenv("ATHENA_VOICE_NAME", "").strip()
        if voice_name:
            engine.setProperty("voice", voice_name)
    except Exception as error:
        logger.warning("Initialisation de la synthèse vocale impossible", exc_info=True)
        raise VoiceUnavailableError(
            "Moteur de synthèse vocale indisponible sur ce PC."
        ) from error

    return engine


def synthesize_speech(text: str, engine=None) -> bytes:
    """Transforme un texte en fichier WAV local."""

    if not is_voice_enabled():
        raise VoiceDisabledError(
            "Interaction vocale désactivée (ATHENA_VOICE_ENABLED=true pour l'activer)."
        )

    if not isinstance(text, str) or not text.strip():
        raise ValueError("Le texte à lire est vide.")

    cleaned = text.strip()

    if len(cleaned) > MAX_SPEECH_CHARS:
        raise ValueError(
            f"Texte trop long pour la lecture vocale (maximum {MAX_SPEECH_CHARS} caractères)."
        )

    tts_engine = engine if engine is not None else _load_tts_engine()

    with tempfile.TemporaryDirectory() as tmp_dir:
        audio_path = Path(tmp_dir) / "speech.wav"

        try:
            tts_engine.save_to_file(cleaned, str(audio_path))
            tts_engine.runAndWait()
        except Exception as error:
            logger.warning("Synthèse vocale impossible", exc_info=True)
            raise VoiceUnavailableError(
                "La synthèse vocale a échoué."
            ) from error

        if not audio_path.is_file() or audio_path.stat().st_size == 0:
            raise VoiceUnavailableError(
                "Aucun son n'a été produit par la synthèse vocale."
            )

        return audio_path.read_bytes()
