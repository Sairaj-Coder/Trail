from __future__ import annotations

import logging
import threading

from config.settings import Settings


class TTSEngine:
    def __init__(self, settings: Settings):
        self.settings = settings
        self._lock = threading.Lock()
        self._engine = None
        if settings.tts_enabled:
            try:
                import pyttsx3

                self._engine = pyttsx3.init()
            except Exception as exc:  # noqa: BLE001
                logging.warning("TTS unavailable, falling back to text output: %s", exc)

    def speak(self, text: str) -> None:
        print(f"{self.settings.assistant_name}: {text}")
        if not self._engine:
            return
        with self._lock:
            self._engine.say(text)
            self._engine.runAndWait()

    def stop(self) -> None:
        if self._engine:
            self._engine.stop()
