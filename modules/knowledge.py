from __future__ import annotations

import sqlite3
import time
from pathlib import Path

from config.settings import Settings


class LocalKnowledgeBase:
    """Offline document store with a simple text-search fallback.

    This keeps the first version dependency-light. FAISS can be layered in by
    storing embeddings beside each chunk and replacing search() with vector lookup.
    """

    def __init__(self, settings: Settings):
        self.settings = settings
        Path(settings.database_path).parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(settings.database_path, check_same_thread=False)
        self.connection.execute(
            """
            CREATE TABLE IF NOT EXISTS knowledge_chunks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source TEXT NOT NULL,
                content TEXT NOT NULL,
                tags TEXT NOT NULL DEFAULT '',
                created_at REAL NOT NULL
            )
            """
        )
        self.connection.commit()

    def add_text(self, source: str, content: str, tags: str = "") -> None:
        for chunk in self._chunk(content):
            self.connection.execute(
                "INSERT INTO knowledge_chunks(source, content, tags, created_at) VALUES (?, ?, ?, ?)",
                (source, chunk, tags, time.time()),
            )
        self.connection.commit()

    def search(self, query: str, limit: int = 6) -> list[str]:
        terms = [term for term in query.lower().split() if len(term) > 3][:8]
        if not terms:
            return []
        clauses = " OR ".join(["LOWER(content) LIKE ?"] * len(terms))
        rows = self.connection.execute(
            f"SELECT source, content FROM knowledge_chunks WHERE {clauses} ORDER BY created_at DESC LIMIT ?",
            [f"%{term}%" for term in terms] + [limit],
        ).fetchall()
        return [f"{source}: {content}" for source, content in rows]

    def _chunk(self, content: str, size: int = 900) -> list[str]:
        words = content.split()
        return [" ".join(words[index : index + size]) for index in range(0, len(words), size)] or [content]
