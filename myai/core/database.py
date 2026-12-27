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

    def insert_memory_ignore(self, category, content, source):
        now = self.now()
        with self.connect() as db:
            db.execute(
                "INSERT OR IGNORE INTO long_term_memory (category, content, source, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (category, content, source, now, now)
            )

    def upsert_auto_memories(self, memories):
        """Добавляет новые факты и обновляет дату точных нормализованных повторов."""
        now = self.now()
        added = 0
        refreshed = 0
        with self.connect() as db:
            existing_rows = db.execute("SELECT id, content FROM long_term_memory").fetchall()
            normalized = {normalize_memory_text(content): int(row_id) for row_id, content in existing_rows}
            for item in memories:
                content = " ".join(str(item.get("content", "")).split()).strip()
                if not content:
                    continue
                key = normalize_memory_text(content)
                if not key:
                    continue
                if key in normalized:
                    db.execute("UPDATE long_term_memory SET updated_at=? WHERE id=?", (now, normalized[key]))
                    refreshed += 1
                    continue
                cur = db.execute(
                    "INSERT INTO long_term_memory (category, content, source, created_at, updated_at) "
                    "VALUES (?, ?, 'auto', ?, ?)",
                    (item.get("category", "Общее"), content, now, now)
                )
                normalized[key] = int(cur.lastrowid)
                added += 1
        return added, refreshed
