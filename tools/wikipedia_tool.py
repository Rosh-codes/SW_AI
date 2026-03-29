"""
tools/wikipedia_tool.py  [CUSTOM TOOL 2]
-----------------------------------------
Retrieves a concise summary of any topic from Wikipedia.

Uses the public Wikipedia REST API — no API key required.
Reference: https://en.wikipedia.org/api/rest_v1/
"""

from __future__ import annotations

import urllib.parse
from typing import Any, Dict, Optional

import requests

from base_tool import BaseTool

_SUMMARY_URL   = "https://en.wikipedia.org/api/rest_v1/page/summary/{title}"
_SEARCH_URL    = "https://en.wikipedia.org/w/api.php"
_TIMEOUT_SECS  = 10
_HEADERS       = {"User-Agent": "PersonalAssistantAgent/1.0 (educational project)"}


def _search_wikipedia(query: str) -> Optional[str]:
    """
    Use Wikipedia's opensearch to find the best-matching article title for a
    free-text query.  Returns the canonical title string, or None on failure.
    """
    params = {
        "action":   "opensearch",
        "search":   query,
        "limit":    1,
        "format":   "json",
        "namespace": 0,
    }
    try:
        resp = requests.get(_SEARCH_URL, params=params, headers=_HEADERS, timeout=_TIMEOUT_SECS)
        resp.raise_for_status()
        data = resp.json()
        titles: list = data[1]
        return titles[0] if titles else None
    except Exception:  # noqa: BLE001
        return None


class WikipediaTool(BaseTool):
    """
    CUSTOM TOOL – fetches a Wikipedia article summary for any topic.

    The tool first performs an opensearch to find the best-matching article,
    then retrieves its extract (introduction paragraph) via the REST API.
    Handles disambiguation pages and missing articles gracefully.
    """

    @property
    def name(self) -> str:
        return "search_wikipedia"

    @property
    def description(self) -> str:
        return (
            "Looks up a topic on Wikipedia and returns a concise summary "
            "(the introduction section of the article). "
            "Useful for factual questions about people, places, events, concepts, "
            "science, history, and more. "
            "The query can be a person's name, a place, an event, or any topic."
        )

    def execute(self, query: str, language: Optional[str] = "en") -> str:
        """
        Args:
            query:    The topic to look up, e.g. 'Albert Einstein', 'Eiffel Tower'.
            language: Wikipedia language edition to use (ISO 639-1 code, default 'en').
                      E.g. 'fr' for French Wikipedia.

        Returns:
            A paragraph-length summary of the Wikipedia article, plus the URL.
        """
        if not query.strip():
            return "Error: No search query provided."

        lang = (language or "en").strip().lower()
        base_summary_url = f"https://{lang}.wikipedia.org/api/rest_v1/page/summary/{{title}}"
        base_search_url  = f"https://{lang}.wikipedia.org/w/api.php"

        # Step 1: Search for the best-matching article title
        canonical_title = self._search(query, base_search_url)
        if not canonical_title:
            return (
                f"Error: No Wikipedia article found for '{query}'. "
                "Try a different spelling or a more specific term."
            )

        # Step 2: Fetch the article summary
        encoded_title = urllib.parse.quote(canonical_title, safe="")
        url           = base_summary_url.format(title=encoded_title)

        try:
            response = requests.get(url, headers=_HEADERS, timeout=_TIMEOUT_SECS)
            response.raise_for_status()
            data = response.json()
        except requests.exceptions.ConnectionError:
            return "Error: Could not connect to Wikipedia."
        except requests.exceptions.Timeout:
            return "Error: Wikipedia request timed out."
        except requests.exceptions.HTTPError as exc:
            if exc.response.status_code == 404:
                return f"Error: Wikipedia page not found for '{canonical_title}'."
            return f"Error: Wikipedia returned HTTP {exc.response.status_code}."
        except ValueError:
            return "Error: Could not parse Wikipedia's response."

        # Step 3: Extract useful content
        page_type = data.get("type", "")
        if page_type == "disambiguation":
            # Return the disambiguation description so the user can refine
            description = data.get("description", "")
            return (
                f"'{canonical_title}' is a disambiguation page ({description}). "
                "Please be more specific, e.g. include a year, nationality, or field."
            )

        title   = data.get("title", canonical_title)
        extract = data.get("extract", "").strip()
        wiki_url = data.get("content_urls", {}).get("desktop", {}).get("page", "")

        if not extract:
            return f"Error: No summary available for '{title}'."

        # Trim to a reasonable length (~500 chars / ~3-4 sentences)
        max_chars = 600
        if len(extract) > max_chars:
            # Cut at the last sentence boundary within the limit
            cut = extract[:max_chars].rfind(". ")
            extract = extract[: cut + 1] if cut > 100 else extract[:max_chars] + "…"

        result = f"Wikipedia — {title}\n\n{extract}"
        if wiki_url:
            result += f"\n\nSource: {wiki_url}"
        return result

    # ------------------------------------------------------------------ #
    #  Internal helper                                                      #
    # ------------------------------------------------------------------ #

    @staticmethod
    def _search(query: str, base_search_url: str) -> Optional[str]:
        """Return the top Wikipedia article title for a free-text query."""
        params = {
            "action":    "opensearch",
            "search":    query,
            "limit":     1,
            "format":    "json",
            "namespace": 0,
        }
        try:
            resp = requests.get(
                base_search_url, params=params, headers=_HEADERS, timeout=_TIMEOUT_SECS
            )
            resp.raise_for_status()
            data = resp.json()
            titles: list = data[1]
            return titles[0] if titles else None
        except Exception:  # noqa: BLE001
            return None

    def get_declaration(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": (
                            "The topic or subject to look up on Wikipedia, "
                            "e.g. 'Nikola Tesla', 'Black hole', 'French Revolution', "
                            "'Python programming language'."
                        ),
                    },
                    "language": {
                        "type": "string",
                        "description": (
                            "Wikipedia language edition to use (ISO 639-1 code). "
                            "Default 'en'. Use 'fr' for French, 'de' for German, etc."
                        ),
                    },
                },
                "required": ["query"],
            },
        }
