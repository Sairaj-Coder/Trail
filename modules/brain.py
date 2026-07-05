from __future__ import annotations

import json
import logging
import os
import re
import socket
from dataclasses import dataclass
from enum import Enum

from config.settings import Settings
from modules.memory import MemoryEngine


class IntentType(Enum):
    CONVERSATION = "conversation"
    COMMAND = "command"
    SEARCH = "search"
    KNOWLEDGE = "knowledge"


@dataclass(frozen=True)
class TaskPlan:
    intent: IntentType
    action: str
    brain: str = "offline"
    confidence: float = 0.5


class BrainEngine:
    def __init__(self, settings: Settings, memory: MemoryEngine):
        self.settings = settings
        self.memory = memory

    def plan_tasks(self, user_text: str) -> list[TaskPlan]:
        parts = [p.strip() for p in re.split(r"\b(?:and then|then)\b|;", user_text, flags=re.I) if p.strip()]
        return [self._plan_single(part) for part in parts] or [self._plan_single(user_text)]

    def respond_conversation(self, user_text: str) -> str:
        context = self.memory.recall(user_text)
        route = self._route(user_text=user_text, context=context)
        prompt = self._build_prompt(user_text=user_text, context=context)

        if route == "online":
            try:
                return self._online_generate(prompt)
            except Exception as exc:  # noqa: BLE001
                logging.warning("Online brain failed, using offline brain: %s", exc)

        return self._offline_generate(prompt)

    def summarize_search(self, user_text: str, raw_results: str) -> str:
        prompt = (
            f"You are {self.settings.assistant_name}. Summarize these search results for the user.\n"
            f"User query: {user_text}\n\nResults:\n{raw_results}"
        )
        if self._internet_available():
            try:
                return self._online_generate(prompt)
            except Exception as exc:  # noqa: BLE001
                logging.warning("Online search summary failed: %s", exc)
        return self._offline_generate(prompt)

    def _plan_single(self, text: str) -> TaskPlan:
        lowered = text.lower()
        if lowered.startswith(("open ", "launch ", "run ", "execute ")):
            return TaskPlan(IntentType.COMMAND, text, "offline", 0.9)
        if any(word in lowered for word in ["latest", "current", "today", "news", "weather", "stock price", "search web"]):
            return TaskPlan(IntentType.SEARCH, text, "online", 0.85)
        if any(word in lowered for word in ["my notes", "remember", "document", "knowledge base"]):
            return TaskPlan(IntentType.KNOWLEDGE, text, "offline", 0.75)
        return TaskPlan(IntentType.CONVERSATION, text, self._route(text, []), 0.65)

    def _route(self, user_text: str, context: list[str]) -> str:
        if not self.settings.allow_network or not self._internet_available():
            return "offline"

        lowered = user_text.lower()
        private_signals = ["my password", "private", "local file", "personal note"]
        online_signals = ["latest", "current", "today", "news", "research", "compare recent"]
        complex_signals = ["architecture", "design", "analyze", "debug", "strategy", "prove"]

        if any(signal in lowered for signal in private_signals):
            return "offline"
        if any(signal in lowered for signal in online_signals):
            return "online"
        if len(user_text.split()) > 80 and any(signal in lowered for signal in complex_signals):
            return "online"
        if self.settings.latency_budget == "realtime":
            return "offline"
        return "offline"

    def _build_prompt(self, user_text: str, context: list[str]) -> str:
        memories = "\n".join(f"- {item}" for item in context[: self.settings.max_memory_results])
        return (
            f"You are {self.settings.assistant_name}, a hybrid offline-first assistant.\n"
            f"Personality: {self.settings.personality}.\n"
            "Prefer privacy, be concise, and ask before risky actions.\n\n"
            f"Relevant local memory:\n{memories or '- none'}\n\n"
            f"User: {user_text}\nAssistant:"
        )

    def _offline_generate(self, prompt: str) -> str:
        try:
            import httpx

            response = httpx.post(
                f"{self.settings.ollama_host}/api/generate",
                json={"model": self.settings.ollama_model, "prompt": prompt, "stream": False},
                timeout=20,
            )
            response.raise_for_status()
            payload = response.json()
            return str(payload.get("response", "")).strip() or "I am here, but the local model returned an empty reply."
        except Exception as exc:  # noqa: BLE001
            logging.warning("Offline LLM unavailable: %s", exc)
            return self._fallback_response(prompt)

    def _online_generate(self, prompt: str) -> str:
        import httpx

        api_key = os.getenv(self.settings.openai_api_key_env)
        if not api_key:
            raise RuntimeError(f"{self.settings.openai_api_key_env} is not set")

        response = httpx.post(
            "https://api.openai.com/v1/chat/completions",
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json={
                "model": self.settings.online_model,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.2,
            },
            timeout=self.settings.online_timeout_seconds,
        )
        response.raise_for_status()
        payload = response.json()
        return payload["choices"][0]["message"]["content"].strip()

    def _fallback_response(self, prompt: str) -> str:
        user_line = prompt.rsplit("User:", maxsplit=1)[-1].replace("Assistant:", "").strip()
        return f"I can handle that locally, but the offline model is not running yet. I heard: {user_line}"

    def _internet_available(self) -> bool:
        try:
            socket.create_connection(("1.1.1.1", 53), timeout=1.2).close()
            return True
        except OSError:
            return False
