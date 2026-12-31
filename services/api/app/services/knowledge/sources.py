"""Gestion de la provenance des connaissances ATHENA."""

from dataclasses import dataclass
from datetime import datetime, timezone
import re
from urllib.parse import urlparse


_SHA256_HEX_RE = re.compile(r"^[0-9a-f]{64}$")


@dataclass(frozen=True)
class KnowledgeSource:
    """Décrit la provenance d'une information."""

    title: str
    url: str
    source_type: str
    retrieved_at: datetime
    content_sha256: str | None = None


def create_knowledge_source(
    title: str,
    url: str,
    source_type: str = "web",
    content_sha256: str | None = None,
) -> KnowledgeSource:
    """Crée une source traçable."""

    if not title or not title.strip():
        raise ValueError("Le titre de la source est obligatoire.")

    parsed = urlparse(url)

    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError("URL de source invalide.")

    if source_type not in ("web", "documentation", "research"):
        raise ValueError("Type de source non autorisé.")

    if content_sha256 is not None:
        if (
            not isinstance(content_sha256, str)
            or not _SHA256_HEX_RE.match(content_sha256)
        ):
            raise ValueError(
                "content_sha256 doit être une empreinte SHA-256 hexadécimale en minuscules."
            )

    return KnowledgeSource(
        title=title.strip(),
        url=url,
        source_type=source_type,
        retrieved_at=datetime.now(timezone.utc),
        content_sha256=content_sha256,
    )