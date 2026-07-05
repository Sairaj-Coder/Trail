from __future__ import annotations

import subprocess

from config.settings import Settings
from utils.permissions import PermissionManager, PermissionRequest
from utils.security import validate_shell_command


class AutomationEngine:
    def __init__(self, settings: Settings, permissions: PermissionManager):
        self.settings = settings
        self.permissions = permissions

    def execute(self, action: str) -> str:
        lowered = action.lower().strip()
        if lowered.startswith(("open ", "launch ")):
            app_name = lowered.split(maxsplit=1)[1].strip()
            return self._open_app(app_name)
        if lowered.startswith(("run ", "execute ")):
            command = action.split(maxsplit=1)[1].strip()
            return self._run_shell(command)
        return "I can execute app launches and safe allowlisted shell commands."

    def _open_app(self, app_name: str) -> str:
        command = self.settings.allowed_apps.get(app_name)
        if not command:
            return f"{app_name} is not in the allowed app list."

        request = PermissionRequest("open_app", f"Open {app_name}: {command}", "low")
        if not self.permissions.approve(request):
            return "Permission denied."

        subprocess.Popen(command, shell=True)  # noqa: S602 - command is user-configured allowlist.
        return f"Opening {app_name}."

    def _run_shell(self, command: str) -> str:
        policy = validate_shell_command(command, self.settings.safe_shell_allowlist)
        if not policy.allowed:
            return f"Blocked command: {policy.reason}."

        request = PermissionRequest("shell_command", command, "medium")
        if not self.permissions.approve(request):
            return "Permission denied."

        completed = subprocess.run(command, shell=True, capture_output=True, text=True, timeout=30)  # noqa: S602
        output = (completed.stdout or completed.stderr).strip()
        return output or f"Command finished with exit code {completed.returncode}."
