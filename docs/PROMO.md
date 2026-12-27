# Тексты анонсов (Этап 4)

Все тексты основаны только на проверенных функциях 6.0.0-alpha1. **Не обещать** запуск команд, управление Windows, MQTT/инвертор, веб-поиск внутри чата, облачную синхронизацию и фоновых агентов.

## GitHub Release / GitHub Discussions (RU)

**Заголовок:** My AI Assistant 6.0.0-alpha1 — «Твой компьютер. Твой ИИ. Твои правила.»

**Текст:**
> Представляю My AI Assistant (Алекс) — открытый персональный ИИ-ассистент для Windows под Apache 2.0.
>
> Приложение работает локально через Ollama и Qwen3:8B: потоковый чат, единая долговременная память в SQLite, работа с документами, офлайн-голос (Vosk + Windows TTS) и интерфейс на Tauri 2 с нативным DWM Acrylic.
>
> Два проверяемых преимущества, которые показывает [демонстрация](docs/DEMO.md):
> 1. **Безопасные действия с файлами из чата** — «создай файл: …» / «измени файл: …» открывают редактируемый предпросмотр и записывают файл только после явного подтверждения, с `.bak` и журналом аудита.
> 2. **Безопасное управление Home Assistant** — whitelist сущностей, подтверждение одноразовым токеном, журнал аудита, без произвольных сервисов и автоматизаций.
>
> Установщик Tauri (~53 МБ) полностью автономен: Python, `myai.core`, зависимости и модель Vosk внутри. Классическая сборка PySide6 (~183 МБ) остаётся fallback и используется авто-обновлятелем. Оба прошли CI, включая реальное обновление 5.1.1 → 6.0.0-alpha1 с побайтовым сохранением данных.
>
> Честные границы: запуск произвольных команд, управление Windows, MQTT/инвертор, встроенный веб-поиск и облачная синхронизация **не реализованы** — полный список в `myai/capabilities.py`.
>
> Релиз: https://github.com/TurboFiXXX/my-ai-assistant/releases/tag/v6.0.0-alpha1

## Reddit (r/LocalLLaMA, RU/EN — адаптировать под правила сабреддита)

**Title (EN):** My AI Assistant 6.0.0-alpha1 — local Windows assistant with confirmation-gated file actions and Home Assistant control (Apache 2.0)

**Body (EN):**
> I've been building a local-first personal AI assistant for Windows (Ollama + Qwen3:8B, SQLite memory, offline Vosk voice, Tauri 2 + DWM Acrylic UI).
>
> What I consider actually verifiable in this release:
> - Chat commands like `create file: demo.txt` / `edit file: path | instruction` produce an editable preview and require explicit confirmation before writing; edits create a single `.bak`, paths are isolated to the user files folder, and actions are logged.
> - Home Assistant integration uses an entity whitelist, safe domains only, a one-time confirmation token, and a local audit log. No arbitrary services, automations, MQTT, or chat-driven HA commands.
> - Bundled Tauri installer (~53 MB) includes Python, `myai.core`, dependencies, and the Russian Vosk model — no Python install required. Classic PySide6 build (~183 MB) kept as fallback and for the auto-updater.
>
> Repo: https://github.com/TurboFiXXX/my-ai-assistant
> Demo: https://github.com/TurboFiXXX/my-ai-assistant/blob/main/docs/DEMO.md
> Capability map (source of truth): https://github.com/TurboFiXXX/my-ai-assistant/blob/main/myai/capabilities.py
>
> Honest note: no arbitrary command execution, no Windows settings control, no in-chat web search, no cloud sync yet. Feedback and bug reports welcome.

## Hacker News (Show HN)

**Title:** Show HN: My AI Assistant — local Windows AI with confirmation-gated file actions and Home Assistant control

**Body:** коротко и по фактам из Reddit-версии, обязательно указать честные ограничения, ссылку на `docs/DEMO.md` и `myai/capabilities.py`.

## Telegram / YouTube (контент-план, не публиковать без записи)

1. 30 сек: «создай файл: demo.txt» → предпросмотр → подтверждение → чтение назад (可以看到 `docs/DEMO.md`).
2. 60 сек: обзор интерфейса 6.0.0-alpha1 (стекло, память, задачи, диски, диагностика).
3. 60 сек: Home Assistant на локальном тестовом сервере: whitelist → подтверждение → аудит (без реальных устройств пользователя в кадре).

## Метрики для отслеживания (Этап 4/5)

Загрузки релиза, активные установки, возвращаемость, GitHub Stars, Issues/предложения, контрибьюторы. Не публиковать рекламу до устойчивой обратной связи по первым двум демо.
