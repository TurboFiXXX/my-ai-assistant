<div align="center">
  <img src="assets/banner.png" alt="My AI Assistant — Alex. Your computer. Your AI. Your rules." width="100%">
</div>

<br>
# My AI Assistant

<p align="center">
  <img src="https://img.shields.io/badge/Version-6.0.0--beta1-64748b">
  <img src="https://img.shields.io/badge/Platform-Windows-64748b">
  <img src="https://img.shields.io/badge/License-Apache%202.0-64748b">
  <img src="https://img.shields.io/badge/AI-Ollama-black">
  <img src="https://img.shields.io/badge/Open%20Source-Yes-64748b">
  <a href="https://github.com/sponsors/TurboFiXXX"><img src="https://img.shields.io/badge/Sponsor-♥-ea4aaa"></a>
</p>
<p align="center"><strong>Your computer. Your AI. Your rules.</strong></p>
<p align="center"><a href="README.md">Русский</a> · <a href="README_EN.md">English</a> · <a href="README_RU.txt">Кратко (RU)</a></p>

**My AI Assistant (Alex)** is an open-source personal AI assistant for Windows. It combines local and optional cloud models, long-term memory, conversation history, document workflows, voice, and carefully controlled integrations in one desktop application. Local-first by design: Ollama runs models on your computer by default; cloud providers are opt-in. When a cloud model is selected, chat content is sent to that provider. Local memory and app data remain on your device. No hidden telemetry and no sale of user data.

> **Current version:** 6.0.0-beta1 · **[Official release](https://github.com/TurboFiXXX/my-ai-assistant/releases/tag/v6.0.0-beta1)** · [Changelog](CHANGELOG.md) · [License (Apache 2.0)](LICENSE)

## Positioning

This is not another cloud chat wrapper. Alex is meant to be a **personal AI environment**: it remembers you, works with your files, respects your models and hardware, and keeps your data under your control. We compete on locality, ownership, and honesty about what is actually implemented — not on promises.

The single source of truth for what Alex can and cannot do is [`myai/capabilities.py`](myai/capabilities.py); the same capability map is built into the assistant and shown in **Tools → Capability report**.

## Interface

<p align="center">
  <img src="assets/screenshot-main.png" alt="My AI Assistant 6.0.0-beta1 interface" width="100%">
</p>

## Verifiable demo

[30-second scenario and screenshot](docs/DEMO.md): creating a file from chat with an editable preview and mandatory confirmation — no cloud, no silent writes.

## What actually works in 6.0.0-beta1

- **Local and optional cloud chat**: Ollama models by default, or OpenAI, OpenRouter, Groq, DeepSeek, Together AI and custom OpenAI-compatible HTTPS endpoints. API keys are protected with Windows DPAPI; cloud chat content is sent to the selected provider.
- **Long-term memory** in SQLite with local semantic retrieval, related-fact links, explicit memory controls, and safe extraction of stable facts — without a separate embedding model or cloud service.
- **Documents and safe chat-driven file actions**: PDF, DOCX, XLSX, CSV, TXT, MD and other formats up to 15 MB; chat commands «read file:», «create file:», «edit file: path | instruction» with editable preview, one-time confirmation token, `.bak` before edits, path isolation inside the user files directory, and an audit log.
- **Fully offline voice**: Vosk speech recognition and Windows TTS, with configurable voice options and wake-by-button mode.
- **Conversation history**: semantic search across messages, date/topic filters, and manual insertion of selected excerpts into the current chat.
- **Safe Home Assistant control**: configure URL and long-lived token, browse entities, whitelist allowed entities, and execute commands **only after explicit confirmation** with a one-time token and local audit log (`ha_audit.jsonl`).
- **Export/import** conversations (Markdown / validated JSON archive), backups, SHA-256 verified updates that preserve user data.
- **New Tauri 2 + Rust + React/TypeScript interface** with native DWM Acrylic; the classic PySide6 build is also maintained.

## Honest limitations

**Not implemented** in 6.0.0-beta1: running arbitrary commands/programs outside the user whitelist, PowerShell/CMD/scripts, Windows settings control, arbitrary HA services/automations, MQTT/inverter control, built-in web search inside chat (search opens in your browser), autonomous background operation when the app is closed, and cloud sync. See [`myai/capabilities.py`](myai/capabilities.py).

## Installers (Windows x64)

| Asset | Size | Notes |
|---|---|---|
| `MyAIAssistant_6.0.0-beta1_Tauri_Setup.exe` | See release asset | New interface, **fully autonomous** — Python, `myai.core`, dependencies and Vosk model bundled. No Python needed. |
| `MyAIAssistant_Setup_6.0.0-beta1.exe` | See release asset | Classic PySide6/PyInstaller build (fallback, used by the auto-updater). |

Both require **Ollama** with `qwen3:8b` installed. SHA-256 checksums are published next to each asset in the [release](https://github.com/TurboFiXXX/my-ai-assistant/releases/tag/v6.0.0-beta1).

User data lives separately in `%APPDATA%\MyAIAssistant\` and is preserved across upgrades (verified in CI with a real 5.1.1 → 6.0.0-beta1 upgrade).

## Open Core and principles

- **Community (free, forever):** open source, local models, memory, documents, voice, interface, community and docs. The free core will never be artificially degraded.
- **Future optional services (concept only):** voluntary support, optional cloud sync / encrypted backups, and enterprise deployment — paying for infrastructure and convenience, never for the right to use Alex locally.
- **Never:** hidden monetization, selling user data, ads, or telemetry.

## Build from source

Classic: `pip install -r requirements-build.txt`, `build_windows.bat`, Inno Setup 6.  
New interface: `powershell -File desktop/build_bridge.ps1`, `powershell -File desktop/prepare_resources.ps1`, `cd desktop && npm ci && npx tauri build`.

See [CONTRIBUTING.md](CONTRIBUTING.md), [SECURITY.md](SECURITY.md), and [CHANGELOG.md](CHANGELOG.md).
