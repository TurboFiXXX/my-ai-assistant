<div align="center">
  <img src="assets/banner.png" alt="My AI Assistant — Alex. Your computer. Your AI. Your rules." width="100%">
</div>

<p align="center">
  <img src="https://img.shields.io/badge/Version-6.0.0--beta1-5965d8">
  <img src="https://img.shields.io/badge/Platform-Windows-555555">
  <img src="https://img.shields.io/badge/License-Apache%202.0-8a9b75">
  <img src="https://img.shields.io/badge/Open%20Source-Yes-555555">
</p>

<p align="center"><strong>Your computer. Your AI. Your rules.</strong></p>
<p align="center"><a href="README.md">Русский</a> · <a href="README_EN.md">English</a> · <a href="README_RU.txt">Кратко (RU)</a></p>

**My AI Assistant (Alex)** is a personal AI environment for Windows. It brings local and cloud language models, long-term memory, conversation history, document workflows, voice, and computer tools together in one desktop application.

Ollama is the default local mode. Cloud providers are optional: you choose the provider and model, and decide whether conversation content should be sent to that external service.

> **Current public release:** 6.0.0-beta1 · **[Download release](https://github.com/TurboFiXXX/my-ai-assistant/releases/tag/v6.0.0-beta1)** · **In development: 6.0.1** · [Changelog](CHANGELOG.md) · [Apache 2.0 license](LICENSE) · [Support the project](https://boosty.to/alexnexus)

## Meet Alex

Alex is more than a chat window. It is a desktop environment that combines AI models, memory, documents, voice features, and practical tools while keeping the user in control.

<p align="center">
  <img src="assets/screenshot-main.png" alt="My AI Assistant 6.0.0-beta1 main interface" width="100%">
</p>
<p align="center"><em>My AI Assistant 6.0.0-beta1 main interface</em></p>

## Features

### Models and conversations
- Streaming chat with local models through Ollama.
- Optional cloud models through OpenAI-compatible APIs: OpenAI, OpenRouter, Groq, DeepSeek, Together AI, and custom HTTPS endpoints.
- Provider connection checks and available-model listing.
- Semantic search across conversation history, with date and topic filters; selected snippets can be manually added to the current chat context.

### Long-term memory
- Local SQLite storage for conversation data and remembered facts.
- View, add, and edit memories; explicitly ask Alex to remember something.
- Background extraction of stable facts with filtering for secrets and irrelevant content.
- Local semantic retrieval and links between related facts, without a separate cloud model or LLM weight training.

### Documents and files
- Analyze PDF, DOCX, XLSX, CSV, and supported text formats.
- Create and edit text files from chat with an editable preview.
- File writes require explicit user confirmation; edits create a backup before changing an existing file.
- File operations are restricted to the user files directory and recorded in a local audit log.

### Voice and Home Assistant
- Offline speech recognition with Vosk and Windows TTS for spoken responses.
- Configure the wake phrase, recognition sensitivity, and button-triggered wake mode.
- Connect Home Assistant, browse entities, and control user-approved devices.
- Home Assistant chat actions require explicit confirmation and are recorded in a local audit log. Voice confirmation is limited to the supported safe domains.

### Tools and reliability
- Launch only user-whitelisted applications; open links and supported system tools through confirmation flows.
- Local reminders, diagnostics, conversation export/import.
- Scheduled and manual backups, rotation, and restore with a safety backup.
- Update checks with SHA-256 verification.

## Architecture

<p align="center">
  <img src="assets/screenshot-architecture.png" alt="My AI Assistant architecture" width="100%">
</p>
<p align="center"><em>High-level system components and connections</em></p>

The primary 6.0.0-beta1 interface uses **Tauri 2, Rust, and React/TypeScript** and communicates with the Python backend through a local bridge. The classic **PySide6** build is maintained and built separately.

## Installation

1. Install [Ollama](https://ollama.com/).
2. Download the model:
   ```powershell
   ollama pull qwen3:8b
   ```
3. Open the [6.0.0-beta1 release page](https://github.com/TurboFiXXX/my-ai-assistant/releases/tag/v6.0.0-beta1) and download a Windows x64 installer.
4. Install and launch My AI Assistant.

**Note:** `qwen3:8b` is downloaded separately and is not bundled with the installer. The local mode requires Ollama to be running. Python is not required on the user's machine when using a packaged build.

## Privacy and security

- In local mode, prompts are processed by Ollama on the user's computer.
- Conversation history, memory, and settings are stored locally in `%APPDATA%\\MyAIAssistant\\`.
- Cloud-provider API keys are protected with Windows DPAPI and are not returned to the UI in plaintext.
- When a cloud model is selected, conversation text is sent to the chosen provider. Local memory and history remain on the computer.
- File and system actions are limited to supported workflows, explicit confirmation, and audit logging.

### Current limitations

Version 6.0.0-beta1 does not support arbitrary commands, PowerShell/CMD or scripts, Windows settings control, arbitrary Home Assistant services or automations, MQTT or inverter control, built-in web search with results returned to chat, autonomous operation while the app is closed, or cloud sync.

Web search opens in the system browser: Alex does not read pages or automatically receive search results. The complete capability map is maintained in [myai/capabilities.py](myai/capabilities.py) and inside **Tools → Capability report**.

## Technology

| Technology | Purpose |
|---|---|
| Tauri 2 + Rust | Desktop shell for the new interface |
| React + TypeScript | User interface |
| Python | Application logic and local backend |
| PySide6 | Classic interface |
| Ollama | Local model runtime |
| SQLite | Memory and application data |
| Vosk + Windows TTS | Voice input and speech output |
| PyInstaller + Inno Setup | Classic Windows packaging |

## For contributors

The project is open for testing, feedback, and contributions. Please open an Issue or start a discussion before making substantial changes.

- [Contributing guide](CONTRIBUTING.md)
- [Security policy](SECURITY.md)
- [Changelog](CHANGELOG.md)
- [Capability map](myai/capabilities.py)
- [GitHub Discussions](https://github.com/TurboFiXXX/my-ai-assistant/discussions)

## Project principles

My AI Assistant is developed as a free open-source project under the **Apache 2.0** license. Core local capabilities and the open-source code will remain free. Optional support and additional services may be introduced in the future, but the basic Alex experience will not be artificially restricted and user data will never be sold.

## Support the project

If Alex is useful to you, consider starring the repository, reporting a bug, suggesting an improvement, or supporting development on [Boosty](https://boosty.to/alexnexus).

**Your computer. Your AI. Your rules.**
