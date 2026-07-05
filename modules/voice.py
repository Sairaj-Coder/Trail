from __future__ import annotations

import queue
import threading
from dataclasses import dataclass

from config.settings import Settings


@dataclass(frozen=True)
class VoiceEvent:
    kind: str
    payload: str


class VoiceEngine:
    def __init__(self, settings: Settings, output_queue: "queue.Queue[VoiceEvent]"):
        self.settings = settings
        self.output_queue = output_queue
        self.running = False
        self.thread: threading.Thread | None = None

    def start(self) -> None:
        self.running = True
        if self.settings.text_input_fallback:
            self.thread = threading.Thread(target=self._text_loop, daemon=True)
            self.thread.start()

    def stop(self) -> None:
        self.running = False

    def _text_loop(self) -> None:
        print(f"{self.settings.assistant_name} text mode is ready. Type a request, or Ctrl+C to stop.")
        while self.running:
            try:
                text = input("> ").strip()
            except (EOFError, KeyboardInterrupt):
                self.running = False
                break
            if text:
                self.output_queue.put(VoiceEvent("utterance", text))
