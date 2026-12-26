"""Тонкий локальный HTTP-сервис поверх существующего myai.core.

Не изменяет ядро и не требует новых зависимостей, кроме уже установленной psutil.
Запускается Rust-оболочкой: python -m myai.bridge.server --port N --token T
"""

import argparse
import json
import subprocess
import sys
import threading
import time
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from ..config import DB_PATH, OLLAMA_URL, load_model_settings
from ..core.database import Database
from ..core.diagnostics import check_ollama, check_sqlite
from ..core.ollama import fetch_models

try:
    import psutil
except ImportError:
    psutil = None


TOKEN = ""
STARTED_AT = time.time()
GPU_CACHE = {"time": 0.0, "value": None}
DAY_NAMES = ("Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс")


def gpu_usage():
    """Загрузка GPU через nvidia-smi, если доступна; результат кэшируется на 2 с."""
    now = time.time()
    if now - GPU_CACHE["time"] < 2:
        return GPU_CACHE["value"]
    value = None
    try:
        out = subprocess.check_output(
            [
                "nvidia-smi",
                "--query-gpu=utilization.gpu",
                "--format=csv,noheader,nounits",
            ],
            timeout=1.0,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            stderr=subprocess.DEVNULL,
        )
        value = int(out.decode("utf-8", errors="replace").splitlines()[0].strip())
    except Exception:
        pass
    GPU_CACHE["time"] = now
    GPU_CACHE["value"] = value
    return value


def system_metrics():
    if psutil is None:
        return {"cpu": 0, "ram": 0, "ram_used_gb": 0, "ram_total_gb": 0, "gpu": None, "disks": {}}
    ram = psutil.virtual_memory()
    disks = {}
    for letter in ("C:", "F:"):
        try:
            usage = psutil.disk_usage(letter + "\\")
            disks[letter] = {
                "free_gb": round(usage.free / (1024 ** 3), 1),
                "total_gb": round(usage.total / (1024 ** 3), 1),
                "percent": usage.percent,
            }
        except OSError:
            continue
    return {
        "cpu": round(psutil.cpu_percent(interval=None)),
        "ram": round(ram.percent),
        "ram_used_gb": round(ram.used / (1024 ** 3), 1),
        "ram_total_gb": round(ram.total / (1024 ** 3), 1),
        "gpu": gpu_usage(),
        "disks": disks,
    }


def activity_series(db, days=7):
    """Количество сообщений по дням за последние `days` дней."""
    today = datetime.now().date()
    start = today - timedelta(days=days - 1)
    with db.connect() as con:
        rows = con.execute(
            "SELECT substr(created_at, 1, 10) AS d, COUNT(*) FROM messages "
            "WHERE created_at >= ? GROUP BY d",
            (start.isoformat(),),
        ).fetchall()
    counts = {row[0]: row[1] for row in rows}
    series = []
    for offset in range(days):
        day = start + timedelta(days=offset)
        series.append({
            "date": day.isoformat(),
            "label": DAY_NAMES[day.weekday()],
            "count": counts.get(day.isoformat(), 0),
        })
    return series


def relative_time(iso_text):
    try:
        dt = datetime.fromisoformat(str(iso_text))
        diff = max(0, int((datetime.now() - dt).total_seconds()))
        if diff < 60:
            return "только что"
        if diff < 3600:
            return f"{diff // 60} мин. назад"
        if diff < 86400:
            return f"{diff // 3600} ч. назад"
        return f"{diff // 86400} дн. назад"
    except Exception:
        return ""


def build_dashboard():
    settings = load_model_settings()
    selected_model = settings.get("local_model", "qwen3:8b")
    ollama_check = check_ollama(OLLAMA_URL, timeout=2)
    db_check = check_sqlite(DB_PATH)
    models = []
    if ollama_check["status"] == "OK":
        try:
            models = fetch_models(OLLAMA_URL, timeout=2)
        except Exception:
            models = []

    db = Database(DB_PATH)
    conversations = db.get_conversations()
    memory_rows = db.get_memory_rows()
    with db.connect() as con:
        message_count = con.execute("SELECT COUNT(*) FROM messages").fetchone()[0]
        recent_rows = con.execute(
            "SELECT c.title, MAX(m.created_at) FROM messages m "
            "JOIN conversations c ON c.id = m.conversation_id "
            "GROUP BY c.id ORDER BY MAX(m.created_at) DESC LIMIT 3"
        ).fetchall()

    return {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "ollama": {
            "ok": ollama_check["status"] == "OK",
            "model": selected_model,
            "model_present": selected_model in models,
            "models": models,
        },
        "database": {
            "ok": db_check["status"] == "OK",
            "path": str(DB_PATH),
            "conversations": len(conversations),
            "messages": message_count,
        },
        "memory": {
            "active": True,
            "count": len(memory_rows),
        },
        "activity": activity_series(db),
        "recent": [
            {"title": title, "time": relative_time(ts)}
            for title, ts in recent_rows
        ],
        "system": system_metrics(),
    }


class BridgeHandler(BaseHTTPRequestHandler):
    def _json(self, code, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        # WebView2 запрашивает CORS для fetch с dev-сервера Vite
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "X-Bridge-Token, Content-Type")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.end_headers()
        self.wfile.write(body)

    def _authorized(self):
        return TOKEN and self.headers.get("X-Bridge-Token") == TOKEN

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "X-Bridge-Token, Content-Type")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.end_headers()

    def do_GET(self):
        if not self._authorized():
            self._json(401, {"error": "unauthorized"})
            return
        if self.path == "/api/health":
            self._json(200, {"ok": True, "uptime": round(time.time() - STARTED_AT)})
            return
        if self.path == "/api/dashboard":
            try:
                self._json(200, build_dashboard())
            except Exception as exc:
                self._json(500, {"error": str(exc)})
            return
        self._json(404, {"error": "not found"})

    def log_message(self, fmt, *args):
        # Не засорять консоль Rust каждым опросом
        pass


def main():
    global TOKEN
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--token", required=True)
    args = parser.parse_args()
    TOKEN = args.token

    if psutil is not None:
        psutil.cpu_percent(interval=0.05)  # инициализация счётчика

    server = ThreadingHTTPServer(("127.0.0.1", args.port), BridgeHandler)
    print(f"[myai-bridge] listening on 127.0.0.1:{args.port}", flush=True)
    try:
        server.serve_forever(poll_interval=0.5)
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
