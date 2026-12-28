"""SQLite-хранилище диалогов и долговременной памяти."""

import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

from .text_utils import normalize_memory_text


class Database:
    def __init__(self, db_path):
        self.db_path = Path(db_path)
        self._lock = threading.RLock()
        self.init_schema()

    @contextmanager
    def connect(self):
        with self._lock:
            con = sqlite3.connect(str(self.db_path), timeout=10)
            try:
                con.execute("PRAGMA busy_timeout = 10000")
                yield con
                con.commit()
            except Exception:
                con.rollback()
                raise
            finally:
                con.close()

    def init_schema(self):
        with self.connect() as db:
            # Установленная 5.1.1 проверяет бэкап через sqlite3.deserialize() +
            # PRAGMA quick_check, что не работает с WAL-байтами. Возвращаем БД
            # к journal_mode=DELETE (по умолчанию в 5.1.1) для полной совместимости.
            try:
                mode = db.execute("PRAGMA journal_mode").fetchone()[0]
                if str(mode).casefold() == "wal":
                    db.execute("PRAGMA journal_mode = DELETE")
            except sqlite3.OperationalError:
                pass
            db.execute("PRAGMA foreign_keys = ON")
            db.execute("""
                CREATE TABLE IF NOT EXISTS conversations (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
            """)
            db.execute("""
                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    conversation_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY(conversation_id) REFERENCES conversations(id)
                )
            """)
            db.execute("""
                CREATE INDEX IF NOT EXISTS idx_messages_conversation
                ON messages(conversation_id, id)
            """)
            db.execute("""
                CREATE TABLE IF NOT EXISTS long_term_memory (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    category TEXT NOT NULL DEFAULT 'Общее',
                    content TEXT NOT NULL UNIQUE,
                    source TEXT NOT NULL DEFAULT 'manual',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
            """)
            db.execute("""
                CREATE TABLE IF NOT EXISTS memory_links (
                    source_id INTEGER NOT NULL,
                    target_id INTEGER NOT NULL,
                    score REAL NOT NULL,
                    PRIMARY KEY (source_id, target_id),
                    FOREIGN KEY(source_id) REFERENCES long_term_memory(id) ON DELETE CASCADE,
                    FOREIGN KEY(target_id) REFERENCES long_term_memory(id) ON DELETE CASCADE
                )
            """)

    @staticmethod
    def now():
        return datetime.now().isoformat(timespec="seconds")

    # --- Диалоги ---

    def get_conversations(self):
        with self.connect() as db:
            return db.execute(
                "SELECT id, title FROM conversations ORDER BY updated_at DESC"
            ).fetchall()

    def get_latest_conversation(self):
        with self.connect() as db:
            return db.execute(
                "SELECT id, title FROM conversations ORDER BY updated_at DESC LIMIT 1"
            ).fetchone()

    def create_conversation(self):
        import uuid
        conv_id = str(uuid.uuid4())
        now = self.now()
        with self.connect() as db:
            db.execute(
                "INSERT INTO conversations (id, title, created_at, updated_at) VALUES (?, ?, ?, ?)",
                (conv_id, "Новый чат", now, now)
            )
        return conv_id

    def get_messages(self, conv_id):
        with self.connect() as db:
            return db.execute(
                "SELECT role, content FROM messages WHERE conversation_id=? ORDER BY id",
                (conv_id,)
            ).fetchall()

    def save_message(self, conv_id, role, content):
        now = self.now()
        with self.connect() as db:
            db.execute(
                "INSERT INTO messages (conversation_id, role, content, created_at) VALUES (?, ?, ?, ?)",
                (conv_id, role, content, now)
            )
            db.execute(
                "UPDATE conversations SET updated_at = ? WHERE id = ?",
                (now, conv_id)
            )
            if role == "user":
                title = " ".join(content.split())[:55] or "Новый чат"
                db.execute(
                    "UPDATE conversations SET title = ? WHERE id = ? AND title = 'Новый чат'",
                    (title, conv_id)
                )

    def import_conversation(self, title, messages):
        """Create a new conversation from validated user/assistant messages."""
        import uuid
        conv_id = str(uuid.uuid4())
        now = self.now()
        clean_title = " ".join(str(title or "Импортированный чат").split()).strip()[:200]
        clean_title = clean_title or "Импортированный чат"
        with self.connect() as db:
            db.execute(
                "INSERT INTO conversations (id, title, created_at, updated_at) VALUES (?, ?, ?, ?)",
                (conv_id, clean_title, now, now)
            )
            for role, content in messages:
                db.execute(
                    "INSERT INTO messages (conversation_id, role, content, created_at) VALUES (?, ?, ?, ?)",
                    (conv_id, role, content, now)
                )
        return conv_id

    def get_conversation_title(self, conv_id):
        with self.connect() as db:
            row = db.execute("SELECT title FROM conversations WHERE id=?", (conv_id,)).fetchone()
        return row[0] if row else None

    def rename_conversation(self, conv_id, title):
        with self.connect() as db:
            db.execute("UPDATE conversations SET title=? WHERE id=?", (title, conv_id))

    def delete_conversation(self, conv_id):
        with self.connect() as db:
            db.execute("DELETE FROM messages WHERE conversation_id=?", (conv_id,))
            db.execute("DELETE FROM conversations WHERE id=?", (conv_id,))

    def search_history(self, term, limit=100):
        with self.connect() as db:
            return db.execute(
                """SELECT c.id, c.title, m.role, m.content, m.created_at
                   FROM messages m JOIN conversations c ON c.id=m.conversation_id
                   WHERE c.title LIKE ? OR m.content LIKE ?
                   ORDER BY m.id DESC LIMIT ?""",
                (f"%{term}%", f"%{term}%", limit)
            ).fetchall()

    # --- Долговременная память ---

    def get_memory_rows(self):
        with self.connect() as db:
            rows = db.execute(
                "SELECT id, category, content, source, created_at, updated_at "
                "FROM long_term_memory ORDER BY updated_at DESC, id DESC"
            ).fetchall()
        return [
            {"id": r[0], "category": r[1], "content": r[2],
             "source": r[3], "created_at": r[4], "updated_at": r[5]}
            for r in rows
        ]

    def save_memory_rows(self, rows):
        """Сохраняет редактор памяти без потери записей при конфликте UNIQUE."""
        now = self.now()
        keep_ids = []
        with self.connect() as db:
            for row in rows:
                content = " ".join(str(row.get("content", "")).split()).strip()
                if not content:
                    continue
                category = str(row.get("category", "Общее")).strip() or "Общее"
                source = row.get("source", "manual")
                row_id = row.get("id")
                if row_id:
                    try:
                        db.execute(
                            "UPDATE long_term_memory SET category=?, content=?, source=?, updated_at=? WHERE id=?",
                            (category, content, source, now, row_id)
                        )
                        keep_ids.append(int(row_id))
                        continue
                    except sqlite3.IntegrityError:
                        # Такое содержание уже есть у другой записи — сохраняем существующую.
                        pass
                existing = db.execute(
                    "SELECT id FROM long_term_memory WHERE lower(trim(content))=lower(trim(?))",
                    (content,)
                ).fetchone()
                if existing:
                    db.execute(
                        "UPDATE long_term_memory SET category=?, source=?, updated_at=? WHERE id=?",
                        (category, source, now, existing[0])
                    )
                    keep_ids.append(int(existing[0]))
                else:
                    try:
                        cur = db.execute(
                            "INSERT INTO long_term_memory (category, content, source, created_at, updated_at) "
                            "VALUES (?, ?, ?, ?, ?)",
                            (category, content, source, now, now)
                        )
                        keep_ids.append(int(cur.lastrowid))
                    except sqlite3.IntegrityError:
                        found = db.execute("SELECT id FROM long_term_memory WHERE content=?", (content,)).fetchone()
                        if found:
                            keep_ids.append(int(found[0]))
            existing_ids = [r[0] for r in db.execute("SELECT id FROM long_term_memory").fetchall()]
            remove_ids = [rid for rid in existing_ids if rid not in set(keep_ids)]
            if remove_ids:
                db.executemany("DELETE FROM long_term_memory WHERE id=?", [(rid,) for rid in remove_ids])
        self.rebuild_memory_links()

    def insert_memory_ignore(self, category, content, source):
        now = self.now()
        with self.connect() as db:
            cur = db.execute(
                "INSERT OR IGNORE INTO long_term_memory (category, content, source, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (category, content, source, now, now)
            )
            inserted = cur.rowcount > 0
        if inserted:
            self.rebuild_memory_links()

    def rebuild_memory_links(self, min_score=0.32, max_links_per_row=5):
        """Пересчитывает семантические связи между фактами в локальной SQLite.

        Связи хранятся только между существующими записями и не меняют
        содержимое long_term_memory; при удалении записи исчезают по CASCADE.
        """
        from .semantic import semantic_similarity

        rows = self.get_memory_rows()
        pairs = []
        for i, left in enumerate(rows):
            for right in rows[i + 1:]:
                text_left = f"{left.get('category', '')} {left.get('content', '')}"
                text_right = f"{right.get('category', '')} {right.get('content', '')}"
                score = semantic_similarity(text_left, text_right)
                if score >= min_score:
                    pairs.append((int(left["id"]), int(right["id"]), score))
                    pairs.append((int(right["id"]), int(left["id"]), score))
        # Ограничиваем число связей на запись, оставляя самые сильные.
        by_source = {}
        for src, dst, score in pairs:
            by_source.setdefault(src, []).append((score, dst))
        clean = []
        for src, candidates in by_source.items():
            for score, dst in sorted(candidates, reverse=True)[:max_links_per_row]:
                clean.append((src, dst, score))
        with self.connect() as db:
            db.execute("DELETE FROM memory_links")
            if clean:
                db.executemany(
                    "INSERT OR REPLACE INTO memory_links (source_id, target_id, score) VALUES (?, ?, ?)",
                    clean,
                )
        return len(clean)

    def get_related_memory(self, memory_id, limit=5):
        """Возвращает связанные с фактом записи в порядке силы связи."""
        with self.connect() as db:
            rows = db.execute(
                """SELECT m.id, m.category, m.content, m.source, l.score
                   FROM memory_links l JOIN long_term_memory m ON m.id=l.target_id
                   WHERE l.source_id=? ORDER BY l.score DESC, m.id LIMIT ?""",
                (int(memory_id), int(limit)),
            ).fetchall()
        return [
            {"id": r[0], "category": r[1], "content": r[2], "source": r[3], "score": r[4]}
            for r in rows
        ]

    def upsert_auto_memories(self, memories):
        """Добавляет новые факты, обновляет точные и смысловые повторы."""
        from .semantic import semantic_similarity

        now = self.now()
        added = 0
        refreshed = 0
        with self.connect() as db:
            existing_rows = db.execute("SELECT id, content FROM long_term_memory").fetchall()
            normalized = {normalize_memory_text(content): int(row_id) for row_id, content in existing_rows}
            texts = {int(row_id): content for row_id, content in existing_rows}
            for item in memories:
                content = " ".join(str(item.get("content", "")).split()).strip()
                if not content:
                    continue
                key = normalize_memory_text(content)
                if not key:
                    continue
                matched_id = normalized.get(key)
                if matched_id is None:
                    # Смысловая дедупликация: не создаём второй факт с тем же значением.
                    for row_id, existing_text in texts.items():
                        if semantic_similarity(content, existing_text) >= 0.82:
                            matched_id = row_id
                            break
                if matched_id is not None:
                    db.execute("UPDATE long_term_memory SET updated_at=? WHERE id=?", (now, matched_id))
                    normalized[key] = matched_id
                    refreshed += 1
                    continue
                cur = db.execute(
                    "INSERT INTO long_term_memory (category, content, source, created_at, updated_at) "
                    "VALUES (?, ?, 'auto', ?, ?)",
                    (item.get("category", "Общее"), content, now, now)
                )
                new_id = int(cur.lastrowid)
                normalized[key] = new_id
                texts[new_id] = content
                added += 1
        if added:
            self.rebuild_memory_links()
        return added, refreshed
