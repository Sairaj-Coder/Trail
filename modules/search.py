from __future__ import annotations

import logging

from config.settings import Settings


class SearchEngine:
    def __init__(self, settings: Settings):
        self.settings = settings

    def search(self, query: str) -> str:
        if not self.settings.allow_network:
            return "Network search is disabled. Use local knowledge retrieval instead."

        try:
            from duckduckgo_search import DDGS

            with DDGS() as ddgs:
                results = list(ddgs.text(query, max_results=self.settings.max_search_results))
        except Exception as exc:  # noqa: BLE001
            logging.warning("Search failed: %s", exc)
            return f"Search failed or internet is unavailable: {exc}"

        if not results:
            return "No search results found."

        lines = []
        for item in results:
            title = item.get("title", "Untitled")
            href = item.get("href", "")
            body = item.get("body", "")
            lines.append(f"{title}\n{href}\n{body}")
        return "\n\n".join(lines)
