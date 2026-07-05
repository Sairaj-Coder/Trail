from __future__ import annotations

import importlib.util
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol


class SkillHandler(Protocol):
    def run(self, args: dict, context: dict) -> str: ...


@dataclass(frozen=True)
class SkillDefinition:
    name: str
    intents: list[str]
    offline: bool
    permissions: list[str]
    path: Path


class SkillRegistry:
    def __init__(self, skills_dir: str = "skills"):
        self.skills_dir = Path(skills_dir)
        self.skills: dict[str, SkillDefinition] = {}

    def discover(self) -> None:
        if not self.skills_dir.exists():
            return

        for manifest in self.skills_dir.glob("*/skill.json"):
            with manifest.open("r", encoding="utf-8") as handle:
                raw = json.load(handle)
            definition = SkillDefinition(
                name=raw["name"],
                intents=list(raw.get("intents", [])),
                offline=bool(raw.get("offline", True)),
                permissions=list(raw.get("permissions", [])),
                path=manifest.parent,
            )
            self.skills[definition.name] = definition

    def find_by_intent(self, intent: str) -> list[SkillDefinition]:
        return [skill for skill in self.skills.values() if intent in skill.intents]

    def run(self, skill_name: str, args: dict, context: dict) -> str:
        skill = self.skills[skill_name]
        handler_path = skill.path / "handler.py"
        spec = importlib.util.spec_from_file_location(f"jarvis_skill_{skill.name}", handler_path)
        if spec is None or spec.loader is None:
            raise RuntimeError(f"Cannot load skill handler: {handler_path}")

        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module.run(args=args, context=context)
