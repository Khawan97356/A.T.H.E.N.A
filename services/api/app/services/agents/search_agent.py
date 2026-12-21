"""Recherche par mots-clés dans la documentation locale du dépôt et, en option, sur le web."""

import html
import logging
import os
import re
import urllib.parse
from pathlib import Path

import httpx

from app.services.agents.base import BaseAgent


logger = logging.getLogger(__name__)

# search_agent.py -> agents -> services -> app -> api -> services -> racine du dépôt
ROOT_DIR = Path(__file__).resolve().parents[5]

MAX_RESULTS = 5
MAX_SNIPPET_LENGTH = 240
MAX_FILE_SIZE = 200_000

WEB_SEARCH_ENDPOINT = "https://html.duckduckgo.com/html/"
WEB_SEARCH_TIMEOUT = 10.0
WEB_SEARCH_USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"
)

TRUE_VALUES = {"1", "true", "yes", "on"}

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


def is_web_search_enabled() -> bool:
    """La recherche web est active seulement si ATHENA_WEB_SEARCH_ENABLED vaut true."""

    return (
        os.getenv("ATHENA_WEB_SEARCH_ENABLED", "").strip().lower()
        in TRUE_VALUES
    )


def _clean_html(fragment: str) -> str:
    """Retire les balises HTML et décode les entités."""

    text = re.sub(r"<[^>]+>", "", fragment)

    return html.unescape(text).strip()


def _decode_result_url(url: str) -> str:
    """Récupère l'adresse réelle derrière le lien de redirection DuckDuckGo."""

    url = html.unescape(url)

    if url.startswith("//"):
        url = "https:" + url

    parsed = urllib.parse.urlparse(url)

    if "duckduckgo.com" in parsed.netloc and parsed.path.startswith("/l/"):
        target = urllib.parse.parse_qs(parsed.query).get("uddg")

        if target:
            return target[0]

    return url


def parse_web_results(
    html_text: str,
    limit: int = MAX_RESULTS,
) -> list[dict[str, str]]:
    """Extrait titre, adresse et extrait des résultats de la page DuckDuckGo."""

    blocks = re.split(r'class="result__a"', html_text)[1:]

    results: list[dict[str, str]] = []

    for block in blocks:
        href_match = re.search(r'href="([^"]+)"', block)
        title_match = re.search(r"^[^>]*>(.*?)</a>", block, re.DOTALL)

        if not href_match or not title_match:
            continue

        title = _clean_html(title_match.group(1))
        url = _decode_result_url(href_match.group(1))

        if not title or not url:
            continue

        snippet_match = re.search(
            r'class="result__snippet"[^>]*>(.*?)</a>',
            block,
            re.DOTALL,
        )
        snippet = (
            _clean_html(snippet_match.group(1))
            if snippet_match
            else ""
        )

        results.append(
            {
                "source": "web",
                "title": title,
                "url": url,
                "snippet": snippet[:MAX_SNIPPET_LENGTH],
            }
        )

        if len(results) >= limit:
            break

    return results


def web_search(
    query: str,
    limit: int = MAX_RESULTS,
) -> list[dict[str, str]]:
    """Cherche des pages web avec DuckDuckGo (sans clé API)."""

    try:
        timeout = float(
            os.getenv("ATHENA_WEB_SEARCH_TIMEOUT", str(WEB_SEARCH_TIMEOUT))
        )
    except ValueError:
        timeout = WEB_SEARCH_TIMEOUT

    response = httpx.get(
        WEB_SEARCH_ENDPOINT,
        params={"q": query},
        headers={"User-Agent": WEB_SEARCH_USER_AGENT},
        timeout=timeout,
        follow_redirects=True,
    )
    response.raise_for_status()

    return parse_web_results(response.text, limit=limit)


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
    description = (
        "Recherche par mots-clés dans la documentation locale (docs/ et README.md) "
        "et, si ATHENA_WEB_SEARCH_ENABLED=true, sur le web (DuckDuckGo)."
    )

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

        results = [item[2] for item in matches[:MAX_RESULTS]]

        if is_web_search_enabled():
            try:
                results.extend(web_search(query))
            except Exception:
                logger.warning(
                    "Recherche web indisponible",
                    exc_info=True,
                )

        return {
            "query": query,
            "results": results,
        }
