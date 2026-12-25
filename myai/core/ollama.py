"""Чистые HTTP-взаимодействия с локальным сервером Ollama."""

import json
import urllib.error
import urllib.request

from ..config import OLLAMA_URL


class OllamaError(RuntimeError):
    """Ошибка запроса к локальному серверу Ollama с понятным текстом."""


def read_error_message(exc):
    """Извлекает сообщение об ошибке из тела ответа Ollama, если оно есть."""
    body = ""
    if isinstance(exc, urllib.error.HTTPError):
        try:
            body = exc.read().decode("utf-8", errors="replace")
        except Exception:
            body = ""
    try:
        parsed = json.loads(body)
        if isinstance(parsed, dict) and parsed.get("error"):
            return str(parsed["error"])
    except Exception:
        pass
    return str(exc)


def build_chat_request(model, messages, *, stream=True, options=None, fmt=None, url=OLLAMA_URL):
    payload = {"model": model, "messages": messages, "stream": stream}
    if options is not None:
        payload["options"] = options
    if fmt is not None:
        payload["format"] = fmt
    return urllib.request.Request(
        url.rstrip("/") + "/api/chat",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )


def open_chat_response(request, timeout=600):
    try:
        return urllib.request.urlopen(request, timeout=timeout)
    except urllib.error.HTTPError as exc:
        raise OllamaError(read_error_message(exc)) from exc


def fetch_models(url=OLLAMA_URL, timeout=5):
    with urllib.request.urlopen(url.rstrip("/") + "/api/tags", timeout=timeout) as response:
        data = json.loads(response.read().decode("utf-8"))
    return [m.get("name") for m in data.get("models", []) if m.get("name")]


def parse_auto_memory_response(content):
    """Разбирает JSON от модели извлечения фактов и ограничивает результат."""
    parsed = json.loads(content)
    raw = parsed.get("memories", []) if isinstance(parsed, dict) else []
    allowed = {"Обо мне", "Предпочтения", "Проекты", "Техника", "Учёба", "Работа", "Общее"}
    memories = []
    for item in raw[:2]:
        if not isinstance(item, dict):
            continue
        category = str(item.get("category", "Общее")).strip()
        fact = " ".join(str(item.get("content", "")).split()).strip()
        if category not in allowed:
            category = "Общее"
        if fact and len(fact) <= 240:
            memories.append({"category": category, "content": fact})
    return memories


AUTO_MEMORY_INSTRUCTION = (
    "Проанализируй ТОЛЬКО текст сообщения пользователя ниже. Извлекай максимум 2 факта, "
    "только если пользователь прямо и недвусмысленно сообщает устойчивые сведения о себе, "
    "своих предпочтениях, постоянном проекте, используемой технике/ПО или долгосрочной цели. "
    "Не делай выводов по вопросам, просьбам, гипотетическим сценариям, цитатам, вставленным "
    "документам, текстам третьих лиц или разовым задачам. Не превращай намерение/вопрос "
    "в утверждение о выполненном действии. Не приписывай пользователю сведения, которых "
    "он прямо не сообщил. Сохраняй смысл и степень уверенности исходной фразы. "
    "Если нет однозначного устойчивого факта — верни пустой массив. "
    "Не сохраняй пароли, API-ключи, токены, адреса, финансовые реквизиты и чувствительные "
    "личные данные (здоровье, политика, религия, сексуальная жизнь и т.п.). "
    "Ответь СТРОГО JSON вида "
    '{"memories":[{"category":"Проекты","content":"..."}]} . '
    "Категории: Обо мне, Предпочтения, Проекты, Техника, Учёба, Работа, Общее. "
    "Каждая запись должна быть краткой, до 240 символов.\n\n"
    "Сообщение пользователя:\n"
)
