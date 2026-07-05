# Jarvis Hybrid AI Assistant

Offline-first personal AI assistant with two brains:

- Online brain: cloud LLM/API for current knowledge and heavy reasoning.
- Offline brain: local LLM via Ollama for private, low-latency, no-internet operation.

The assistant is designed to keep working when the internet is gone, then upgrade its intelligence when a network and API key are available.

## Architecture

```text
Remote App / Voice / Text
        |
        v
Input Layer
  - VoiceEngine
  - text fallback
  - remote gateway placeholder
        |
        v
Processing Layer
  - MemoryEngine
  - LocalKnowledgeBase
  - context builder
        |
        v
Decision Layer
  - intent classifier
  - network check
  - complexity estimator
  - privacy filter
        |
        +--------------------+
        |                    |
        v                    v
Offline Brain          Online Brain
  - Ollama              - OpenAI-compatible API
  - local memory        - web/current knowledge
  - local skills        - high-complexity reasoning
        |                    |
        +---------+----------+
                  |
                  v
Action Engine
  - permission prompts
  - app allowlist
  - shell allowlist
                  |
                  v
Output Layer
  - text response
  - pyttsx3 TTS
  - dashboard bridge
```

## Current Implementation

```text
jarvis/
├── main.py
├── config/
│   ├── settings.py
│   └── settings.yaml
├── modules/
│   ├── automation.py
│   ├── brain.py
│   ├── dashboard.py
│   ├── knowledge.py
│   ├── memory.py
│   ├── search.py
│   ├── skills.py
│   ├── tts.py
│   └── voice.py
├── skills/
│   ├── knowledge_retrieval/
│   └── system_control/
├── utils/
│   ├── logger.py
│   ├── permissions.py
│   └── security.py
├── database/
├── models/
└── requirements.txt
```

## Routing Logic

The router prefers offline execution unless there is a clear reason to upgrade.

```python
if internet_is_down:
    use_offline()
elif query_is_private:
    use_offline()
elif query_needs_current_info:
    use_online()
elif query_is_complex and network_is_available:
    use_online()
elif latency_budget == "realtime":
    use_offline()
else:
    use_offline()
```

Offline is preferred for:

- Local commands
- Personal memory
- Local knowledge search
- Routine automation
- Private questions
- Fast responses

Online is preferred for:

- Current events
- Web research
- recent product/API information
- complex architecture or coding work
- low local-confidence answers

## Tech Stack

Recommended baseline:

- Python 3.11+
- Ollama for the offline LLM
- OpenAI-compatible API for the online LLM
- SQLite for persistent memory
- FAISS or Chroma for future semantic memory
- faster-whisper or whisper.cpp for speech-to-text
- pyttsx3 or Piper for offline text-to-speech
- Tailscale/WireGuard for secure remote access

## Setup

```powershell
cd f:\jarvis
python -m venv .venv
.venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Start Ollama separately:

```powershell
ollama serve
ollama pull mistral
```

Optional online brain:

```powershell
$env:OPENAI_API_KEY="your_api_key"
```

## Run

```powershell
python main.py --config config/settings.yaml
```

The current voice layer starts in text fallback mode, so you can type requests directly:

```text
> open vscode
> search latest AI news
> remember that I prefer short technical answers
```

## Configuration

Edit `config/settings.yaml`.

Important settings:

- `allow_network`: enables/disables online search and cloud brain.
- `ollama_model`: local model name.
- `online_model`: cloud model name.
- `latency_budget`: `fast`, `realtime`, or a future custom policy.
- `allowed_apps`: app launch allowlist.
- `safe_shell_allowlist`: safe first-token shell command allowlist.
- `require_confirmation`: permission gate for actions.

## Memory and Learning

`MemoryEngine` stores:

- user interactions
- assistant replies
- repeated phrases
- behavior patterns

The first version uses SQLite. The intended next step is to add embeddings and FAISS-backed semantic recall for documents, notes, code, and past conversations.

## Skill System

Skills live under `skills/<skill_name>/`.

Each skill has:

- `skill.json`: name, intents, permissions, offline capability.
- `handler.py`: executable skill entry point.

Example skills included:

- `system_control`
- `knowledge_retrieval`

## Security Model

The action engine uses:

- explicit app allowlists
- shell command allowlists
- blocked dangerous commands
- confirmation prompts
- simple audit-friendly permission requests

Dangerous or compound shell expressions are blocked by default.

## Mobile Scaling

Recommended mobile architecture:

- Phone: wake word, UI, lightweight intent classifier, cached routines.
- Laptop/home server: main offline brain, memory, local knowledge base.
- Cloud brain: optional upgrade for heavy reasoning and current knowledge.

For true on-device mobile:

- use 1B to 4B quantized models
- keep context windows small
- rely on retrieval over large prompts
- use platform STT/TTS where possible
- sync only encrypted, approved memory categories

## Verification

```powershell
python -m compileall .
```
