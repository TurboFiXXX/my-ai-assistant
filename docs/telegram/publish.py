"""Публикация канала My AI Assistant через Bot API (токен только из окружения)."""
import json
import os
import sys
import urllib.parse
import urllib.request
from pathlib import Path

TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
CHANNEL = os.environ.get("TELEGRAM_CHANNEL", "@myai_assistant_alex").strip()
ROOT = Path(r"C:\Users\Михаил\Documents\Проект по умолчанию\my-ai-assistant")
TG = ROOT / "docs" / "telegram"
API = f"https://api.telegram.org/bot{TOKEN}"


def api(method, **kwargs):
    data = None
    headers = {}
    if "files" in kwargs:
        boundary = "----MyAIBoundary7MA4YWxkTrZu0gW"
        parts = []
        for key, val in kwargs.items():
            if key == "files":
                for fk, path in val.items():
                    parts.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{fk}\"; filename=\"{Path(path).name}\"\r\nContent-Type: application/octet-stream\r\n\r\n".encode())
                    parts.append(Path(path).read_bytes())
                    parts.append(b"\r\n")
            else:
                parts.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{key}\"\r\n\r\n{val}\r\n".encode())
        parts.append(f"--{boundary}--\r\n".encode())
        data = b"".join(parts)
        headers["Content-Type"] = f"multipart/form-data; boundary={boundary}"
    else:
        data = urllib.parse.urlencode(kwargs).encode()
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    req = urllib.request.Request(API + "/" + method, data=data, headers=headers)
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main():
    if not TOKEN:
        raise RuntimeError("TELEGRAM_BOT_TOKEN не задан")
    mode = sys.argv[1] if len(sys.argv) > 1 else "check"
    if mode == "check":
        me = api("getMe")
        print("bot:", me["result"]["username"])
        chat = api("getChat", chat_id=CHANNEL)
        print("chat:", chat["result"].get("title"), chat["result"].get("username"))
        return
    if mode == "publish":
        # 1. Аватар
        try:
            api("setChatPhoto", chat_id=CHANNEL, files={"photo": TG / "avatar.png"})
            print("avatar: OK")
        except Exception as e:
            print("avatar:", e)
        # 2. Описание
        desc = (
            "Твой компьютер. Твой ИИ. Твои правила.\n\n"
            "My AI Assistant (Алекс) — открытый локальный ИИ-ассистент для Windows. "
            "Ollama и Qwen3:8B, долговременная память, документы, офлайн-голос, "
            "безопасные действия с файлами и Home Assistant только после подтверждения. "
            "Без облачной зависимости и скрытой телеметрии. Apache 2.0.\n\n"
            "Релиз: https://github.com/TurboFiXXX/my-ai-assistant/releases/tag/v6.0.0-alpha1"
        )
        try:
            api("setChatDescription", chat_id=CHANNEL, description=desc)
            print("description: OK")
        except Exception as e:
            print("description:", e)
        # 3. Закреплённый пост
        setup = (TG / "SETUP.md").read_text(encoding="utf-8")
        pinned = setup.split("## 4. Закреплённый первый пост (готовый текст)\n\n```\n", 1)[1].split("\n```", 1)[0]
        msg = api("sendMessage", chat_id=CHANNEL, text=pinned, parse_mode="HTML")
        mid = msg["result"]["message_id"]
        api("pinChatMessage", chat_id=CHANNEL, message_id=mid)
        print("pinned post:", mid)
        # 4. Видео-демо с подписью
        caption = setup.split("**Подпись к первому посту с видео:**\n", 1)[1].split("\n\n1.", 1)[0].strip().lstrip("> ").replace("\n> ", "\n")
        with (TG / "demo-file-actions.mp4").open("rb") as f:
            api("sendVideo", chat_id=CHANNEL, video=f, caption=caption)
        print("video: OK")


if __name__ == "__main__":
    main()
