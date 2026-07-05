from __future__ import annotations

import shlex
from dataclasses import dataclass


DANGEROUS_PATTERNS = {
    "rm",
    "del",
    "erase",
    "format",
    "shutdown",
    "restart-computer",
    "invoke-expression",
    "iex",
    "curl",
    "wget",
}


@dataclass(frozen=True)
class CommandPolicyResult:
    allowed: bool
    reason: str


def first_token(command: str) -> str:
    try:
        parts = shlex.split(command, posix=False)
    except ValueError:
        parts = command.split()
    return parts[0].lower() if parts else ""


def validate_shell_command(command: str, allowlist: list[str]) -> CommandPolicyResult:
    lowered = command.lower()
    token = first_token(command)

    if not token:
        return CommandPolicyResult(False, "empty command")

    if any(pattern in lowered for pattern in ["|", "&&", "||", ";", "`", "$("]):
        return CommandPolicyResult(False, "compound shell expressions are blocked")

    if token in DANGEROUS_PATTERNS:
        return CommandPolicyResult(False, f"{token} is blocked")

    if token not in {item.lower() for item in allowlist}:
        return CommandPolicyResult(False, f"{token} is not in the safe shell allowlist")

    return CommandPolicyResult(True, "allowed")
