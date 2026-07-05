import argparse
import logging
import queue
import signal
import threading
import time
from dataclasses import dataclass
from typing import Optional

from config.settings import Settings, load_settings
from modules.automation import AutomationEngine
from modules.brain import BrainEngine, IntentType, TaskPlan
from modules.dashboard import DashboardBridge, run_dashboard
from modules.memory import MemoryEngine
from modules.search import SearchEngine
from modules.tts import TTSEngine
from modules.voice import VoiceEngine, VoiceEvent
from utils.logger import configure_logging
from utils.permissions import PermissionManager, PermissionRequest


@dataclass
class RuntimeState:
    running: bool = True
    last_status: str = "idle"
    last_user_text: str = ""
    last_assistant_text: str = ""


class JarvisAssistant:
    def __init__(self, settings: Settings, bridge: DashboardBridge | None = None):
        self.settings = settings
        self.bridge = bridge
        self.state = RuntimeState()
        self.events: "queue.Queue[VoiceEvent]" = queue.Queue(maxsize=64)
        self.shutdown_event = threading.Event()

        permission_provider = self._permission_provider
        self.permissions = PermissionManager(settings=settings, provider=permission_provider)

        self.memory = MemoryEngine(settings)
        self.voice = VoiceEngine(settings=settings, output_queue=self.events)
        self.brain = BrainEngine(settings=settings, memory=self.memory)
        self.search = SearchEngine(settings=settings)
        self.automation = AutomationEngine(settings=settings, permissions=self.permissions)
        self.tts = TTSEngine(settings=settings)

        self.worker_thread = threading.Thread(target=self._event_loop, daemon=True)

    def start(self) -> None:
        logging.info("Starting Jarvis assistant.")
        self.worker_thread.start()
        self.voice.start()

        while self.state.running:
            time.sleep(0.2)

    def stop(self) -> None:
        if not self.state.running:
            return

        logging.info("Stopping Jarvis assistant.")
        self.state.running = False
        self.shutdown_event.set()
        self.voice.stop()
        self.tts.stop()
        self.memory.close()

    def _event_loop(self) -> None:
        while self.state.running:
            try:
                event = self.events.get(timeout=0.3)
            except queue.Empty:
                continue

            if event.kind == "error":
                logging.error("Voice error: %s", event.payload)
                self._push_log(f"Voice error: {event.payload}")
                continue

            if event.kind != "utterance":
                continue

            user_text = str(event.payload).strip()
            if not user_text:
                continue

            self.state.last_user_text = user_text
            self.state.last_status = "processing"
            logging.info("User: %s", user_text)
            self._sync_dashboard()

            try:
                response = self._handle_utterance(user_text)
            except Exception as exc:  # noqa: BLE001
                logging.exception("Error while handling utterance: %s", exc)
                response = "I hit an internal error while processing that request."

            self.state.last_assistant_text = response
            self.state.last_status = "speaking"
            self._sync_dashboard()
            self.tts.speak(response)
            self.state.last_status = "idle"
            self._sync_dashboard()

    def _handle_utterance(self, user_text: str) -> str:
        self.memory.store_interaction(role="user", content=user_text, metadata={})
        plans = self.brain.plan_tasks(user_text)

        answers: list[str] = []
        for plan in plans:
            answer = self._execute_plan(plan=plan, user_text=user_text)
            answers.append(answer)

        final_answer = " ".join([a for a in answers if a]).strip()
        if not final_answer:
            final_answer = "Done."

        self.memory.store_interaction(
            role="assistant",
            content=final_answer,
            metadata={"plans": [p.intent.value for p in plans]},
        )
        self.memory.learn_from_interaction(user_text=user_text, assistant_text=final_answer)
        return final_answer

    def _execute_plan(self, plan: TaskPlan, user_text: str) -> str:
        if plan.intent == IntentType.COMMAND:
            return self.automation.execute(plan.action)

        if plan.intent == IntentType.SEARCH:
            web_results = self.search.search(plan.action)
            return self.brain.summarize_search(user_text=user_text, raw_results=web_results)

        return self.brain.respond_conversation(user_text=user_text)

    def _permission_provider(self, request: PermissionRequest, timeout_seconds: int) -> bool:
        if self.bridge:
            approved = self.bridge.request_permission(request=request, timeout_seconds=timeout_seconds)
            self._push_log(
                f"Permission {'approved' if approved else 'denied'}: [{request.action}] {request.details}"
            )
            return approved

        print(f"[Permission Required] {request.action}: {request.details}")
        try:
            value = input(f"Approve? (y/N) within {timeout_seconds}s: ").strip().lower()
        except Exception:  # noqa: BLE001
            return False
        return value in {"y", "yes"}

    def _sync_dashboard(self) -> None:
        if not self.bridge:
            return
        self.bridge.update_state(
            status=self.state.last_status,
            user_text=self.state.last_user_text,
            assistant_text=self.state.last_assistant_text,
        )

    def _push_log(self, message: str) -> None:
        if self.bridge:
            self.bridge.push_log(message)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Local Jarvis-like AI assistant")
    parser.add_argument("--config", default="config/settings.yaml", help="Path to settings YAML")
    parser.add_argument("--debug", action="store_true", help="Enable debug logs")
    parser.add_argument("--dashboard", action="store_true", help="Run with PyQt dashboard")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    settings = load_settings(args.config)
    configure_logging(debug=args.debug or settings.debug)

    bridge = DashboardBridge() if args.dashboard else None
    assistant = JarvisAssistant(settings=settings, bridge=bridge)

    def handle_signal(_signum: int, _frame: Optional[object]) -> None:
        assistant.stop()

    signal.signal(signal.SIGINT, handle_signal)
    signal.signal(signal.SIGTERM, handle_signal)

    if args.dashboard:
        worker = threading.Thread(target=assistant.start, daemon=True)
        worker.start()
        run_dashboard(bridge=bridge, stop_event=assistant.shutdown_event)  # type: ignore[arg-type]
        assistant.stop()
    else:
        assistant.start()


if __name__ == "__main__":
    main()
