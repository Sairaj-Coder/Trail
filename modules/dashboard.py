from __future__ import annotations

import threading
from dataclasses import dataclass, field

from utils.permissions import PermissionRequest


@dataclass
class DashboardBridge:
    status: str = "idle"
    user_text: str = ""
    assistant_text: str = ""
    logs: list[str] = field(default_factory=list)

    def update_state(self, status: str, user_text: str, assistant_text: str) -> None:
        self.status = status
        self.user_text = user_text
        self.assistant_text = assistant_text

    def push_log(self, message: str) -> None:
        self.logs.append(message)

    def request_permission(self, request: PermissionRequest, timeout_seconds: int) -> bool:
        print(f"[Dashboard Permission] {request.action}: {request.details}")
        return False


def run_dashboard(bridge: DashboardBridge, stop_event: threading.Event) -> None:
    print("Dashboard stub active. Full PyQt dashboard can be layered on this bridge.")
    try:
        while not stop_event.is_set():
            stop_event.wait(0.5)
    except KeyboardInterrupt:
        stop_event.set()
