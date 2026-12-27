# Публикация канала через бота (одна команда)

Токен бота уже передан в этой сессии и **не записан в репозиторий**. С этой машины `api.telegram.org` недоступен (таймаут сети), поэтому выполни команду у себя в PowerShell — она подключится к Telegram через твой интернет и опубликует весь стартовый пакет.

## 1. Проверка бота

```powershell
$env:TELEGRAM_BOT_TOKEN = "ВСТАВЬ_СВОЙ_ТОКЕН"
$env:TELEGRAM_CHANNEL = "@myai_assistant_alex"
python "C:\Users\Михаил\Documents\Проект по умолчанию\my-ai-assistant\docs\telegram\publish.py" check
```

Должно вывести:
```
bot: myai_assistant_pub_bot
chat: My AI Assistant — Алекс myai_assistant_alex
```

## 2. Публикация всего пакета

```powershell
python "C:\Users\Михаил\Documents\Проект по умолчанию\my-ai-assistant\docs\telegram\publish.py" publish
```

Скрипт выполнит:
1. `setChatPhoto` — аватар `avatar.png`;
2. `setChatDescription` — описание канала;
3. `sendMessage` + `pinChatMessage` — закреплённый первый пост;
4. `sendVideo` — видео-демо `demo-file-actions.mp4` с подписью.

## Если канал ещё не создан

Сначала создай его по `docs/telegram/SETUP.md` (2 минуты), добавь бота администратором с правом «Публиковать сообщения» — и только потом запускай `publish`.

## Если канал приватный

Вместо `@myai_assistant_alex` укажи числовой ID канала (например `-1001234567890`) в `$env:TELEGRAM_CHANNEL`.

## Безопасность

Токен задаётся только в переменной окружения текущей консоли и не сохраняется в файлах проекта. После публикации можешь закрыть окно PowerShell.
