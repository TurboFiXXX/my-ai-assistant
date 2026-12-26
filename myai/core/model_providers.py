"""Транспорт облачных моделей с OpenAI-compatible Chat Completions API."""

import json
import urllib.request
import urllib.error
from urllib.parse import urlsplit


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Prevent credential-bearing API requests from following redirects."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def open_cloud_request(request, timeout=20):
    """Open a cloud API request without following HTTP redirects."""
    opener = urllib.request.build_opener(_NoRedirectHandler)
    return opener.open(request, timeout=timeout)


def normalize_api_base_url(value):
    """Validate an HTTPS API URL, allowing plain HTTP only for exact loopback hosts."""
    base_url = (value or "https://api.openai.com/v1").strip().rstrip("/")
    parsed = urlsplit(base_url)
    if (
        parsed.scheme not in ("https", "http")
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError("Укажи корректный API endpoint без логина, пароля, query и fragment.")
    try:
        port = parsed.port
    except ValueError as exc:
        raise ValueError("Укажи корректный API endpoint с допустимым портом.") from exc
    if port is not None and not 1 <= port <= 65535:
        raise ValueError("Порт API endpoint должен быть в диапазоне от 1 до 65535.")
    is_loopback = parsed.hostname.lower() in ("localhost", "127.0.0.1", "::1")
    if parsed.scheme != "https" and not (parsed.scheme == "http" and is_loopback):
        raise ValueError("Адрес API должен использовать HTTPS (кроме локального сервера).")
    return base_url


def build_cloud_request(settings, api_key, messages, stream=True, generation_settings=None):
    base_url = normalize_api_base_url(settings.get("base_url"))
    model = (settings.get("model") or "").strip()
    if not model:
        raise ValueError("Укажи название облачной модели.")
    if not api_key:
        raise ValueError("API-ключ не сохранён. Открой настройки моделей.")
    generation = generation_settings or {}
    temperature = float(generation.get("temperature", 0.7))
    top_p = float(generation.get("top_p", 0.9))
    max_tokens = int(generation.get("max_tokens", 2048))
    if not 0.0 <= temperature <= 2.0 or not 0.0 < top_p <= 1.0 or not 1 <= max_tokens <= 32768:
        raise ValueError("Некорректные параметры генерации облачной модели.")
    payload = {
        "model": model,
        "messages": messages,
        "stream": bool(stream),
        "temperature": temperature,
        "top_p": top_p,
        "max_tokens": max_tokens,
    }
    request = urllib.request.Request(
        base_url + "/chat/completions",
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": "Bearer " + api_key,
        },
        method="POST",
    )
    return request


def parse_cloud_error(exc):
    try:
        body = exc.read().decode("utf-8", errors="replace")
        data = json.loads(body)
        error = data.get("error", {})
        if isinstance(error, dict):
            return str(error.get("message") or error.get("code") or body)
        return str(error or body)
    except Exception:
        return str(exc)


def cloud_stream_content(raw_line):
    line = raw_line.decode("utf-8", errors="replace").strip()
    if not line or line.startswith(":") or not line.startswith("data:"):
        return "", False
    data = line[5:].strip()
    if data == "[DONE]":
        return "", True
    try:
        event = json.loads(data)
        choices = event.get("choices") or []
        if not choices:
            return "", False
        delta = choices[0].get("delta") or {}
        content = delta.get("content", "")
        if isinstance(content, list):
            content = "".join(
                part.get("text", "") for part in content if isinstance(part, dict)
            )
        return str(content or ""), False
    except (ValueError, TypeError):
        return "", False



def fetch_cloud_models(settings, api_key, timeout=20):
    """Fetch available model IDs from an OpenAI-compatible /models endpoint."""
    base_url = normalize_api_base_url(settings.get("base_url"))
    if not api_key:
        raise ValueError("API-ключ не сохранён. Открой настройки моделей.")
    request = urllib.request.Request(
        base_url + "/models",
        headers={"Authorization": "Bearer " + api_key, "Accept": "application/json"},
        method="GET",
    )
    try:
        with open_cloud_request(request, timeout=timeout) as response:
            raw = response.read(2 * 1024 * 1024 + 1)
        if len(raw) > 2 * 1024 * 1024:
            raise RuntimeError("Ответ со списком моделей превышает допустимый размер 2 МБ.")
        payload = json.loads(raw.decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise RuntimeError(parse_cloud_error(exc)) from exc
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise RuntimeError("API вернул некорректный JSON со списком моделей.") from exc
    if not isinstance(payload, dict) or not isinstance(payload.get("data"), list):
        raise RuntimeError("API не вернул список моделей в формате OpenAI-compatible.")
    model_ids = set()
    for item in payload["data"][:5000]:
        if not isinstance(item, dict):
            continue
        model_id = item.get("id")
        if isinstance(model_id, str):
            model_id = model_id.strip()
            if model_id and len(model_id) <= 200:
                model_ids.add(model_id)
    if not model_ids:
        raise RuntimeError("Провайдер не вернул доступных моделей.")
    return sorted(model_ids, key=str.casefold)[:1000]


def verify_cloud_connection(settings, api_key, timeout=20):
    request = build_cloud_request(
        settings, api_key,
        [{"role": "user", "content": "Reply with OK."}],
        stream=False,
    )
    try:
        with open_cloud_request(request, timeout=timeout) as response:
            result = json.loads(response.read().decode("utf-8"))
        choices = result.get("choices") or []
        if not choices:
            raise RuntimeError("API ответил, но не вернул ни одного варианта ответа.")
        return True
    except urllib.error.HTTPError as exc:
        raise RuntimeError(parse_cloud_error(exc)) from exc
