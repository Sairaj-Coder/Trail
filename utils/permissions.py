from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from config.settings import Settings


@dataclass(frozen=True)
class PermissionRequest:
    action: str
    details: str
    risk: str = "medium"


PermissionProvider = Callable[[PermissionRequest, int], bool]


class PermissionManager:
    def __init__(self, settings: Settings, provider: PermissionProvider):
        self.settings = settings
        self.provider = provider

    def approve(self, request: PermissionRequest) -> bool:
        if self.settings.auto_approve_trusted and request.risk == "low":
            return True
        if not self.settings.require_confirmation and request.risk == "low":
            return True
        return self.provider(request, self.settings.permission_timeout_seconds)
