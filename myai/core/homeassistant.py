"""Безопасный клиент Home Assistant с явным списком разрешённых сущностей.

Принципы:
- только локально настроенный адрес и токен из integrations.json;
- управление разрешено исключительно для сущностей из whitelist (по entity_id);
- только безопасные домены и сервисы (switch/light/fan/cover/lock/climate/media_player/input_boolean/script/scene);
- запрещены произвольные сервисы, шаблоны, automation, shell_command, python_script и т.п.;
- для любого изменения требуется явное подтверждение пользователя (двухшаговый approve_token);
- все попытки и результаты пишутся в локальный журнал аудита.
"""

import json
import re
import threading
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

from ..config import DATA_DIR

ENTITY_ID_RE = re.compile(r"^[a-z][a-z0-9_]*\.[a-z][a-z0-9_]*$")
ALLOWED_DOMAINS = {
    "switch", "light", "fan", "cover", "lock", "climate",
    "media_player", "input_boolean", "script", "scene",
}
SERVICE_MAP = {
    "switch": {"turn_on", "turn_off", "toggle"},
    "light": {"turn_on", "turn_off", "toggle"},
    "fan": {"turn_on", "turn_off", "toggle"},
    "cover": {"open_cover", "close_cover", "stop_cover", "toggle"},
    "lock": {"lock", "unlock"},
    "climate": {"turn_on", "turn_off"},
    "media_player": {"turn_on", "turn_off", "toggle", "play_media"},
    "input_boolean": {"turn_on", "turn_off", "toggle"},
    "script": {"turn_on"},
    "scene": {"turn_on"},
}
READABLE_DOMAINS = ALLOWED_DOMAINS | {"sensor", "binary_sensor", "device_tracker", "person", "weather", "sun", "zone"}
AUDIT_PATH = DATA_DIR / "ha_audit.jsonl"
INTEGRATIONS_PATH = DATA_DIR / "integrations.json"
_pending = {}
_lock = threading.Lock()


def _load_config(integrations):
    integr = integrations
    if integr is None:
        try:
            raw = json.loads(INTEGRATIONS_PATH.read_text(encoding="utf-8"))
            integr = {
                "url": str(raw.get("ha_url") or ""),
                "token": str(raw.get("ha_token") or ""),
                "allowed_entities": raw.get("allowed_entities") or [],
            }
        except Exception:
            integr = {"url": "", "token": "", "allowed_entities": []}
    url = str(integr.get("url") or "").strip().rstrip("/")
    token = str(integr.get("token") or "").strip()
    allowed = integr.get("allowed_entities") or []
    if isinstance(allowed, str):
        allowed = [x.strip() for x in allowed.split(",") if x.strip()]
    allowed = sorted({str(x).strip() for x in allowed if ENTITY_ID_RE.fullmatch(str(x).strip())})
    return url, token, allowed


def _headers(integrations):
    _, token, _ = _load_config(integrations)
    h = {"Accept": "application/json", "Content-Type": "application/json"}
    if token:
        h["Authorization"] = "Bearer " + token
    return h


def _request(integrations, path, method="GET", payload=None, timeout=5):
    url, _, _ = _load_config(integrations)
    if not url or not url.startswith(("http://", "https://")):
        raise ValueError("Некорректный адрес Home Assistant")
    req = urllib.request.Request(
        url + path,
        data=json.dumps(payload).encode("utf-8") if payload is not None else None,
        headers=_headers(integrations),
        method=method,
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8")
        return json.loads(raw) if raw else None


def audit(event, **fields):
    """Пишет строку JSON в локальный журнал (без токена)."""
    try:
        AUDIT_PATH.parent.mkdir(parents=True, exist_ok=True)
        row = {"at": datetime.now().astimezone().isoformat(timespec="seconds"), "event": event, **fields}
        with AUDIT_PATH.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    except OSError:
        pass


def list_entities(integrations):
    """Возвращает сущности, отфильтрованные по безопасным доменам, с пометкой разрешения."""
    url, _, allowed = _load_config(integrations)
    if not url:
        return {"connected": False, "entities": [], "allowed": []}
    try:
        states = _request(integrations, "/api/states")
    except Exception as exc:
        audit("ha_list_failed", error=str(exc))
        return {"connected": False, "entities": [], "allowed": allowed, "error": str(exc)}
    entities = []
    for row in states:
        eid = str(row.get("entity_id") or "")
        domain = eid.split(".", 1)[0]
        if domain not in READABLE_DOMAINS:
            continue
        entities.append({
            "entity_id": eid,
            "domain": domain,
            "state": row.get("state"),
            "friendly_name": (row.get("attributes") or {}).get("friendly_name") or eid,
            "unit": (row.get("attributes") or {}).get("unit_of_measurement"),
            "allowed": eid in allowed,
            "controllable": domain in SERVICE_MAP,
        })
    entities.sort(key=lambda e: (not e["allowed"], e["domain"], e["entity_id"]))
    audit("ha_list_ok", count=len(entities), allowed=len(allowed))
    return {"connected": True, "entities": entities, "allowed": allowed}


def parse_chat_command(text, integrations):
    """Разбирает команду управления умным домом из чата.

    Возвращает (entity_id, action) только если сущность входит в whitelist
    и действие разрешено SERVICE_MAP. Иначе выбрасывает ValueError с понятной
    причиной. Произвольные сервисы, шаблоны и автоматизации не поддерживаются.
    """
    from .semantic import semantic_similarity, word_set

    raw = " ".join(str(text or "").split()).strip()
    if not raw:
        return None
    lower = raw.casefold()
    intent_patterns = (
        (r"(?i)^(?:включи|включить|зажги|зажечь|turn\s+on|switch\s+on)\b", "turn_on"),
        (r"(?i)^(?:выключи|выключить|погаси|погасить|turn\s+off|switch\s+off)\b", "turn_off"),
        (r"(?i)^(?:переключи|переключить|toggle)\b", "toggle"),
        (r"(?i)^(?:открой|открыть|подними|поднять|open|raise)\b", "open_cover"),
        (r"(?i)^(?:закрой|закрыть|опусти|опустить|close|lower)\b", "close_cover"),
        (r"(?i)^(?:останови|остановить|stop)\s+(?:шторы|жалюзи|ворота|blinds|curtains|cover|gate)\b", "stop_cover"),
        (r"(?i)^(?:заблокируй|заблокировать|запри|запереть|lock)\b", "lock"),
        (r"(?i)^(?:разблокируй|разблокировать|отпри|отпереть|unlock)\b", "unlock"),
    )
    action = None
    for pattern, mapped in intent_patterns:
        if re.search(pattern, raw):
            action = mapped
            break
    if action is None:
        return None
    # «открой дверь» / «запри дверь» для домена lock
    if action == "open_cover" and re.search(r"(?i)\b(?:двер[ьи]|зам[око]|ворота|door|gate|lock)\b", raw):
        action = "unlock"
    elif action == "close_cover" and re.search(r"(?i)\b(?:двер[ьи]|зам[око]|ворота|door|gate|lock)\b", raw):
        action = "lock"

    url, _, allowed = _load_config(integrations)
    if not url:
        raise ValueError("Home Assistant не настроен")
    if not allowed:
        raise ValueError("Нет разрешённых к управлению сущностей Home Assistant")
    try:
        states = _request(integrations, "/api/states")
    except Exception as exc:
        audit("ha_chat_states_failed", error=str(exc))
        raise ValueError("Не удалось получить список сущностей Home Assistant") from exc

    target_words = word_set(raw)
    candidates = []
    for row in states:
        eid = str(row.get("entity_id") or "")
        if eid not in allowed or not ENTITY_ID_RE.fullmatch(eid):
            continue
        domain = eid.split(".", 1)[0]
        if domain not in SERVICE_MAP or action not in SERVICE_MAP[domain]:
            continue
        name = str((row.get("attributes") or {}).get("friendly_name") or eid)
        score = semantic_similarity(raw, name)
        name_words = word_set(name)
        # Устойчивость к падежам («лампу» ↔ «Лампа»): сравниваем корни от 4 символов.
        stems_a = {w[:4] for w in target_words if len(w) >= 4}
        stems_b = {w[:4] for w in name_words if len(w) >= 4}
        overlap = len(target_words & name_words) + len(stems_a & stems_b)
        if eid.casefold() in lower or name.casefold() in lower:
            score += 1.0
        if overlap:
            score += 0.30 * min(overlap, 3)
        if score > 0.20:
            candidates.append((score, eid, action))
    if not candidates:
        raise ValueError(
            "Команда не соответствует ни одной разрешённой сущности Home Assistant. "
            "Проверьте whitelist на экране «Home Assistant»."
        )
    candidates.sort(key=lambda item: item[0], reverse=True)
    return candidates[0][1], candidates[0][2]


def propose_action(integrations, entity_id, action):
    """Создаёт Pending-предложение; Return: dict с approve_token и описанием."""
    entity_id = str(entity_id or "").strip()
    action = str(action or "").strip()
    url, _, allowed = _load_config(integrations)
    if not url:
        raise ValueError("Home Assistant не настроен")
    if not ENTITY_ID_RE.fullmatch(entity_id):
        raise ValueError("Некорректный entity_id")
    domain = entity_id.split(".", 1)[0]
    if domain not in SERVICE_MAP or action not in SERVICE_MAP[domain]:
        raise ValueError(f"Действие «{action}» для домена «{domain}» не разрешено")
    if entity_id not in allowed:
        raise ValueError(f"Сущность «{entity_id}» не входит в список разрешённых")
    if action == "play_media":
        raise ValueError("В этой версии воспроизведение медиа не поддерживается")
    import secrets
    token = secrets.token_urlsafe(16)
    with _lock:
        _pending[token] = {"entity_id": entity_id, "action": action, "at": datetime.now().timestamp()}
    audit("ha_action_proposed", entity_id=entity_id, action=action)
    return {
        "approve_token": token,
        "entity_id": entity_id,
        "action": action,
        "domain": domain,
        "service": f"{domain}.{action}",
        "summary": f"Выполнить {domain}.{action} для {entity_id}",
        "expires_in": 120,
    }


def execute_action(integrations, approve_token, confirmed=False):
    """Выполняет действие только после явного подтверждения и проверки токена."""
    if not confirmed:
        raise ValueError("Требуется явное подтверждение пользователя")
    with _lock:
        proposal = _pending.pop(str(approve_token or ""), None)
    if not proposal:
        raise ValueError("Предложение не найдено или уже использовано")
    if datetime.now().timestamp() - proposal["at"] > 120:
        raise ValueError("Срок действия подтверждения истёк (120 секунд)")
    entity_id, action = proposal["entity_id"], proposal["action"]
    _, _, allowed = _load_config(integrations)
    if entity_id not in allowed:
        raise ValueError("Сущность больше не разрешена")
    domain = entity_id.split(".", 1)[0]
    if domain not in SERVICE_MAP or action not in SERVICE_MAP[domain]:
        raise ValueError("Действие не разрешено")
    try:
        result = _request(
            integrations,
            f"/api/services/{domain}/{action}",
            method="POST",
            payload={"entity_id": entity_id},
        )
    except Exception as exc:
        audit("ha_action_failed", entity_id=entity_id, action=action, error=str(exc))
        raise
    audit("ha_action_executed", entity_id=entity_id, action=action)
    return {"ok": True, "entity_id": entity_id, "action": action, "service": f"{domain}.{action}", "result": result}
