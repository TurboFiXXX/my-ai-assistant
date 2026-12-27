"""Markdown export for saved conversations."""

from datetime import datetime


ROLE_LABELS = {
    "user": "Пользователь",
    "assistant": "Алекс",
    "system": "Системное сообщение",
}


def format_conversation_markdown(title, messages, exported_at=None):
    """Format database message rows as a readable, portable Markdown transcript."""
    title = " ".join(str(title or "Разговор").split()).strip() or "Разговор"
    timestamp = exported_at or datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %Z")
    lines = [f"# {title}", "", f"_Экспортировано: {timestamp}_", ""]
    for role, content in messages:
        body = str(content or "").strip()
        if not body:
            continue
        speaker = ROLE_LABELS.get(str(role).casefold(), str(role or "Сообщение"))
        lines.extend((f"### {speaker}", "", body, ""))
    return "\n".join(lines).rstrip() + "\n"
