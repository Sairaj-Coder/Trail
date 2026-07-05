from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

try:
    import yaml
except ModuleNotFoundError:  # pragma: no cover - used before dependencies are installed.
    yaml = None


@dataclass
class Settings:
    debug: bool = False
    assistant_name: str = "Jarvis"
    personality: str = "calm, precise, private, and lightly conversational"

    allow_network: bool = True
    online_timeout_seconds: float = 8.0
    latency_budget: str = "fast"
    online_model: str = "gpt-4.1-mini"
    openai_api_key_env: str = "OPENAI_API_KEY"

    ollama_host: str = "http://localhost:11434"
    ollama_model: str = "mistral"
    offline_model_temperature: float = 0.2

    database_path: str = "database/jarvis.sqlite3"
    vector_index_path: str = "database/memory.index"
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    max_memory_results: int = 6
    max_search_results: int = 5

    wake_word: str = "jarvis"
    whisper_model: str = "base.en"
    whisper_compute_type: str = "int8"
    text_input_fallback: bool = True
    tts_enabled: bool = True
    tts_engine: str = "pyttsx3"

    require_confirmation: bool = True
    permission_timeout_seconds: int = 25
    auto_approve_trusted: bool = False
    allowed_apps: dict[str, str] = field(default_factory=dict)
    safe_shell_allowlist: list[str] = field(default_factory=lambda: ["dir", "echo", "python", "pip", "where", "whoami"])

    remote_enabled: bool = False
    remote_bind_host: str = "127.0.0.1"
    remote_bind_port: int = 8765


def _merge_settings(raw: dict[str, Any]) -> Settings:
    defaults = Settings()
    data = defaults.__dict__ | {k: v for k, v in raw.items() if hasattr(defaults, k)}
    return Settings(**data)


def load_settings(path: str) -> Settings:
    config_path = Path(path)
    if not config_path.exists():
        return Settings()

    with config_path.open("r", encoding="utf-8") as handle:
        raw = yaml.safe_load(handle) if yaml else _parse_simple_yaml(handle.read())
        raw = raw or {}

    if not isinstance(raw, dict):
        raise ValueError(f"Settings file must contain a mapping: {path}")

    return _merge_settings(raw)


def _parse_simple_yaml(text: str) -> dict[str, Any]:
    """Parse the simple key/value YAML used by the default settings file."""
    data: dict[str, Any] = {}
    current_key: str | None = None

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue

        if line.startswith("- ") and current_key:
            data.setdefault(current_key, []).append(_coerce_scalar(line[2:].strip()))
            continue

        if ":" not in line:
            continue

        key, value = line.split(":", 1)
        key = key.strip()
        value = value.strip()
        current_key = key

        if not value:
            data[key] = [] if key.endswith("allowlist") else {}
            continue

        data[key] = _coerce_scalar(value)

    return data


def _coerce_scalar(value: str) -> Any:
    value = value.strip().strip('"').strip("'")
    if value.lower() in {"true", "false"}:
        return value.lower() == "true"
    try:
        return int(value)
    except ValueError:
        pass
    try:
        return float(value)
    except ValueError:
        return value
