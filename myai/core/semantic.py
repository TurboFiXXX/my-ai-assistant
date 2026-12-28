"""Локальный семантический поиск без моделей и внешних зависимостей.

Идея: нормализация + лёгкий стемминг + смысловые группы (concept expansion)
+ character n-gram сходство. Это не нейросетевые эмбеддинги, но позволяет
находить тексты по смыслу и теме («прошивка» ↔ «обновление микроконтроллера»,
«ноутбук» ↔ «компьютер»), оставаясь полностью офлайн и детерминированным.
"""

import re
import unicodedata

# Смысловые группы: слово → понятийный тег. Позволяет сопоставлять
# разные формулировки одной темы без словарных эмбеддингов.
CONCEPT_GROUPS = {
    "Проекты": ("проект", "разработка", "разработчик", "код", "программа", "приложение", "репозиторий", "ассистент", "модуль", "функция", "алгоритм", "архитектура"),
    "Техника": ("компьютер", "ноутбук", "пк", "сервер", "железо", "процессор", "видеокарта", "память", "диск", "ssd", "usb", "esp32", "микроконтроллер", "прошивка", "плата", "датчик", "сеть", "роутер", "wifi", "bluetooth", "windows", "linux", "ollama", "python", "sqlite", "docker"),
    "Умный дом": ("дом", "умный", "освещение", "свет", "лампа", "выключатель", "розетка", "отопление", "термостат", "температура", "шторы", "замок", "датчик", "homeassistant", "mqtt", "инвертор", "солнечный", "энергия", "электричество"),
    "Предпочтения": ("нравится", "люблю", "предпочитаю", "выбираю", "стиль", "тема", "оформление", "цвет", "язык", "тон", "формат"),
    "Обо мне": ("зовут", "имя", "возраст", "работаю", "учусь", "профессия", "специальность", "город", "живу", "семья"),
    "Работа": ("работа", "офис", "команда", "начальник", "задача", "срок", "отчёт", "встреча", "клиент", "проект"),
    "Учёба": ("учёба", "университет", "институт", "курс", "экзамен", "диплом", "курсовая", "практика", "урок", "обучение"),
    "Общение": ("попроси", "помоги", "объясни", "расскажи", "покажи", "сделай", "напиши", "вопрос", "ответ"),
    "Данные": ("данные", "база", "бэкап", "резерв", "копия", "экспорт", "импорт", "архив", "файл", "документ", "память", "история", "сохрани"),
    "Настройка": ("настрой", "конфиг", "параметр", "установи", "установка", "подключ", "подключение", "запуск", "запусти"),
}

# Обратный индекс: слово → множество понятийных тегов.
_WORD_TO_CONCEPTS = {}
for _concept, _words in CONCEPT_GROUPS.items():
    for _word in _words:
        _WORD_TO_CONCEPTS.setdefault(_word.strip(), set()).add(_concept)

STOP_WORDS = {
    "когда", "какой", "какая", "какие", "почему", "зачем", "можешь", "помнишь",
    "сделай", "расскажи", "покажи", "пожалуйста", "мне", "меня", "тебя",
    "есть", "было", "будет", "чтобы", "как", "что", "это", "или", "для",
    "при", "про", "над", "после", "перед", "который", "которая", "которые",
    "сейчас", "вообще", "всегда", "тоже", "мой", "моя", "мои", "мое",
    "этого", "этот", "твоя", "твой", "если", "то", "не", "да", "ну", "уже",
    "бы", "ли", "же", "вот", "очень", "просто", "почти",
}

_WORD_RE = re.compile(r"[a-zа-яё0-9_+-]{3,}")
_COMMON_SUFFIXES = (
    "ования", "ение", "ение", "ания", "яния", "ирование", "изация",
    "ами", "ями", "ого", "его", "ому", "ему", "ыми", "ими", "ах", "ях", "ов", "ев",
    "ей", "ой", "ий", "ый", "ая", "яя", "ое", "ее", "ые", "ие", "ую", "юю", "ом", "ем",
    "ам", "ям", "ас", "яс", "ат", "ят", "ать", "ять", "ить", "еть", "уть", "но", "ло",
    "ла", "ли", "ны", "ть", "ся", "сь", "ал", "ил", "ел", "ул", "ка", "ки", "ия",
    "инг", "tion", "ing", "ed", "es", "s",
)


def normalize_text(text):
    """Приводит текст к нижнему регистру, убирает диакритику и лишние пробелы."""
    value = unicodedata.normalize("NFKD", str(text or "").casefold())
    value = "".join(ch for ch in value if not unicodedata.combining(ch))
    return " ".join(value.split())


def stem(word):
    """Очень лёгкий суффиксный стеммер для русского/английского (без словарей)."""
    word = word.casefold()
    if len(word) <= 4:
        return word
    for suffix in _COMMON_SUFFIXES:
        if word.endswith(suffix) and len(word) - len(suffix) >= 3:
            return word[:-len(suffix)]
    return word


def tokenize(text, *, drop_stop_words=True):
    """Возвращает список нормализованных токенов (со стеммингом)."""
    cleaned = normalize_text(text)
    tokens = []
    for raw in _WORD_RE.findall(cleaned):
        if drop_stop_words and raw in STOP_WORDS:
            continue
        tokens.append(stem(raw))
    return tokens


def word_set(text, *, drop_stop_words=True):
    return set(tokenize(text, drop_stop_words=drop_stop_words))


def concepts_of(text):
    """Понятийные теги текста по смысловым группам."""
    cleaned = normalize_text(text)
    found = set()
    for word in _WORD_RE.findall(cleaned):
        found.update(_WORD_TO_CONCEPTS.get(word, ()))
        root = stem(word)
        for known, tags in _WORD_TO_CONCEPTS.items():
            if root == stem(known):
                found.update(tags)
    return found


def _char_ngrams(text, size=3):
    padded = " " + normalize_text(text) + " "
    if len(padded) < size:
        return {padded}
    return {padded[i:i + size] for i in range(len(padded) - size + 1)}


def semantic_similarity(text_a, text_b):
    """Сходство двух текстов в диапазоне [0, 1].

    Комбинирует:
      - точные/стеммированные совпадения слов;
      - понятийные связи (синонимы и темы);
      - character 3-gram сходство (устойчиво к опечаткам и словоформам).
    """
    a = normalize_text(text_a)
    b = normalize_text(text_b)
    if not a or not b:
        return 0.0
    words_a, words_b = word_set(a), word_set(b)
    concepts_a, concepts_b = concepts_of(a), concepts_of(b)
    shared_words = len(words_a & words_b)
    shared_concepts = len(concepts_a & concepts_b)
    ngrams_a, ngrams_b = _char_ngrams(a), _char_ngrams(b)
    ngram_score = len(ngrams_a & ngrams_b) / max(1, min(len(ngrams_a), len(ngrams_b)))

    word_score = shared_words / max(1, min(len(words_a), len(words_b))) if words_a and words_b else 0.0
    concept_score = shared_concepts / max(1, min(len(concepts_a), len(concepts_b))) if concepts_a and concepts_b else 0.0
    # Точное слово важнее понятийного тега, но тег allows matched meaning
    # при разных формулировках.
    score = 0.50 * word_score + 0.30 * concept_score + 0.20 * ngram_score
    return round(min(1.0, score), 4)


def semantic_rank(query, items, *, text_key="content", min_score=0.12, limit=20):
    """Ранжирует записи по смысловому сходству с запросом.

    Возвращает список (score, item) в порядке убывания релевантности.
    Записи ниже `min_score` отбрасываются, чтобы не подставлять шум.
    """
    q_words = word_set(query)
    q_concepts = concepts_of(query)
    ranked = []
    for item in items:
        text = item.get(text_key, "") if isinstance(item, dict) else str(item)
        full_text = " ".join(str(item.get(k, "")) for k in ("category", "content")) if isinstance(item, dict) else str(item)
        w = word_set(full_text)
        c = concepts_of(full_text)
        shared_words = len(q_words & w)
        shared_concepts = len(q_concepts & c)
        if not shared_words and not shared_concepts:
            continue
        score = semantic_similarity(query, full_text)
        if score < min_score:
            continue
        # Небольшой бонус за точное совпадение ключевых слов в запросе.
        if shared_words:
            score = min(1.0, score + 0.05 * min(shared_words, 3))
        ranked.append((round(score, 4), item))
    ranked.sort(key=lambda pair: pair[0], reverse=True)
    return ranked[:limit]
