"""Каталог интеграций My AI Assistant 6.0.

Каталог описывает реальные состояния подключений и не выполняет сетевых
запросов при импорте. Подключения активируются отдельными адаптерами.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Integration:
    id: str
    name: str
    description: str
    category: str
    status: str
    details: str


INTEGRATIONS = (
    Integration(
        "ollama", "Ollama", "Локальная языковая модель и генерация ответов.",
        "ИИ и модели", "connected", "Используется текущим приложением."
    ),
    Integration(
        "voice", "Голосовой интерфейс", "Распознавание речи и озвучивание ответов.",
        "Голос", "available", "Используются локальные голосовые компоненты."
    ),
    Integration(
        "documents", "Документы и файлы", "Чтение и анализ поддерживаемых документов.",
        "Рабочие инструменты", "available", "Доступны существующие инструменты работы с файлами."
    ),
    Integration(
        "home_assistant", "Home Assistant", "Устройства, датчики, состояния и сценарии умного дома.",
        "Умный дом", "planned", "Следующий кандидат на отдельный API-адаптер."
    ),
    Integration(
        "web_search", "Интернет-поиск", "Поиск в интернете и анализ веб-страниц.",
        "Интернет", "planned", "Требуется отдельный провайдер поиска и управление источниками."
    ),
    Integration(
        "desktop", "Управление компьютером", "Разрешённые локальные действия и автоматизация.",
        "Рабочие инструменты", "available", "Доступны существующие инструменты; расширение будет идти через безопасные адаптеры."
    ),
)


STATUS_LABELS = {
    "connected": "Подключено",
    "available": "Доступно",
    "planned": "В разработке",
    "error": "Требует внимания",
}


def list_integrations():
    """Вернуть неизменяемый каталог интеграций."""
    return INTEGRATIONS


def get_integration(integration_id):
    """Найти интеграцию по стабильному идентификатору."""
    return next((item for item in INTEGRATIONS if item.id == integration_id), None)


__all__ = ["Integration", "INTEGRATIONS", "STATUS_LABELS", "list_integrations", "get_integration"]
