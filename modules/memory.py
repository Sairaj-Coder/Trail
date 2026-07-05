from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path
from typing import Any

from config.settings import Settings


class MemoryEngine:
    def __init__(self, settings: Settings):
        self.settings = settings
        Path(settings.database_path).parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(settings.database_path, check_same_thread=False)
        self._init_schema()

    def store_interaction(self, role: str, content: str, metadata: dict[str, Any]) -> None:
        self.connection.execute(
            "INSERT INTO interactions(role, content, metadata, created_at) VALUES (?, ?, ?, ?)",
            (role, content, json.dumps(metadata), time.time()),
        )
        self.connection.commit()

    def learn_from_interaction(self, user_text: str, assistant_text: str) -> None:
        phrase = " ".join(user_text.lower().split()[:8])
        if not phrase:
            return
        self.connection.execute(
            """
            INSERT INTO behavior_patterns(pattern, count, last_seen_at)
            VALUES (?, 1, ?)
            ON CONFLICT(pattern) DO UPDATE SET
                count = count + 1,
                last_seen_at = excluded.last_seen_at
            """,
            (phrase, time.time()),
        )
        self.connection.commit()

    def recall(self, query: str) -> list[str]:
        terms = [term for term in query.lower().split() if len(term) > 3][:6]
        if not terms:
            return []

        clauses = " OR ".join(["LOWER(content) LIKE ?"] * len(terms))
        rows = self.connection.execute(
            f"SELECT content FROM interactions WHERE {clauses} ORDER BY created_at DESC LIMIT ?",
            [f"%{term}%" for term in terms] + [self.settings.max_memory_results],
        ).fetchall()
        return [row[0] for row in rows]

    def close(self) -> None:
        self.connection.close()

    def _init_schema(self) -> None:
        self.connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS interactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                metadata TEXT NOT NULL DEFAULT '{}',
                created_at REAL NOT NULL
            );

            CREATE TABLE IF NOT EXISTS memories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                type TEXT NOT NULL,
                content TEXT NOT NULL,
                source TEXT NOT NULL DEFAULT 'local',
                importance REAL NOT NULL DEFAULT 0.5,
                confidence REAL NOT NULL DEFAULT 0.5,
                created_at REAL NOT NULL,
                updated_at REAL NOT NULL
            );

            CREATE TABLE IF NOT EXISTS behavior_patterns (
                pattern TEXT PRIMARY KEY,
                count INTEGER NOT NULL,
                last_seen_at REAL NOT NULL
            );
            """
        )
        self.connection.commit()
