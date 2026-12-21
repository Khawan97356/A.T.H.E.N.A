"""Recherche par mots-clés dans la documentation locale du dépôt."""

import os
import re
from pathlib import Path

from app.services.agents.base import BaseAgent

# search_agent.py -> agents -> services -> app -> api -> services -> racine du dépôt
ROOT_DIR = Path(__file__).resolve().parents[5]

MAX_RESULTS = 5
MAX_SNIPPET_LENGTH = 240
MAX_FILE_SIZE = 200_000

HEADING_RE = re.compile(r"^#{1,6}\s+(.*)$", re.MULTILINE)
WORD_RE = re.compile(r"[\w'-]+")


def _sections(content: str) -> list[tuple[str, str]]:
    """Découpe un fichier Markdown en (titre, texte) par titre."""
    matches = list(HEADING_RE.finditer(content))

    if not matches:
        return [("", content)]

    sections: list[tuple[str, str]] = []

    preamble = content[: matches[0].start()].strip()

    if preamble:
        sections.append(("", preamble))

    for index, match in enumerate(matches):
        end = (
            matches[index + 1].start()
            if index + 1 < len(matches)
            else len(content)
        )
        body = content[match.end() : end].strip()
        sections.append((match.group(1).strip(), body))

    return sections


def _snippet(text: str, terms: list[str]) -> str:
    """Extrait un court passage autour du premier mot trouvé."""
    collapsed = " ".join(text.split())
    lower = collapsed.lower()

    positions = [
        lower.find(term)
        for term in terms
        if term in lower
    ]

    if not positions:
        return collapsed[:MAX_SNIPPET_LENGTH]

    position = min(positions)
    start = max(0, position - 60)
    end = min(len(collapsed), position + MAX_SNIPPET_LENGTH - 60)

    prefix = "..." if start > 0 else ""
    suffix = "..." if end < len(collapsed) else ""

    return f"{prefix}{collapsed[start:end]}{suffix}"


class SearchAgent(BaseAgent):
    name = "search_agent"
    description = "Recherche par mots-clés dans la documentation locale (docs/ et README.md)."

    def __init__(self, docs_dir: str | Path | None = None):
        configured = docs_dir if docs_dir is not None else os.getenv("ATHENA_DOCS_DIR")
        self.docs_dir = Path(configured) if configured else ROOT_DIR / "docs"
        self.root_dir = self.docs_dir.parent

    def _files(self) -> list[Path]:
        files: list[Path] = []

        readme = self.root_dir / "README.md"

        if readme.is_file():
            files.append(readme)

        if self.docs_dir.is_dir():
            files.extend(sorted(self.docs_dir.glob("*.md")))

        return files

    def execute(
        self,
        query: str,
    ) -> dict:
        terms = list(
            dict.fromkeys(
                word
                for word in WORD_RE.findall(query.lower())
                if len(word) > 1
            )
        )

        if not terms:
            return {
                "query": query,
                "results": [],
            }

        matches: list[tuple[int, int, dict]] = []

        for path in self._files():
            try:
                content = path.read_text(encoding="utf-8")[:MAX_FILE_SIZE]
            except (OSError, UnicodeDecodeError):
                continue

            try:
                source = path.relative_to(self.root_dir).as_posix()
            except ValueError:
                source = path.name

            for order, (title, body) in enumerate(_sections(content)):
                haystack = f"{title}\n{body}".lower()
                lower_title = title.lower()

                score = sum(1 for term in terms if term in haystack)

                if score == 0:
                    continue

                # Un mot trouvé dans le titre compte davantage.
                score += sum(2 for term in terms if term in lower_title)

                matches.append(
                    (
                        score,
                        order,
                        {
                            "source": source,
                            "title": title or source,
                            "snippet": _snippet(body or title, terms),
                        },
                    )
                )

        matches.sort(key=lambda item: (-item[0], item[1]))

        return {
            "query": query,
            "results": [item[2] for item in matches[:MAX_RESULTS]],
        }
