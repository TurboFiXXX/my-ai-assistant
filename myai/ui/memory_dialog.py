"""Локальный менеджер долговременной памяти."""

from datetime import datetime

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QComboBox,
    QListWidget, QListWidgetItem, QPushButton, QInputDialog, QMessageBox, QFileDialog,
)

from ..core.memory import (dedupe_memory_rows, find_duplicate_groups,
                            export_memory_backup, save_memory_backup, parse_memory_backup, merge_memory_backup)
from .styles import dialog_stylesheet


class MemoryDialog(QDialog):
    def __init__(self, parent, rows, theme="dark"):
        super().__init__(parent)
        self.setWindowTitle("Долговременная память")
        self.setMinimumSize(560, 430)
        self.setStyleSheet(dialog_stylesheet(theme))
        self.rows = rows
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 22)
        layout.setSpacing(14)

        title = QLabel("Долговременная память")
        title.setObjectName("dialogTitle")
        layout.addWidget(title)

        filters = QHBoxLayout()
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Поиск по записям памяти…")
        self.category_filter = QComboBox()
        self.category_filter.addItem("Все категории")
        for category in sorted({r.get("category", "Общее") for r in rows}):
            self.category_filter.addItem(category)
        filters.addWidget(self.search_edit, 1)
        filters.addWidget(self.category_filter)
        layout.addLayout(filters)
        self.search_edit.textChanged.connect(self.refresh)
        self.category_filter.currentTextChanged.connect(self.refresh)

        intro = QLabel(
            "Записи хранятся только на этом компьютере в базе данных приложения.\n"
            "Экспорт создаёт JSON-копию; импорт добавляет отсутствующие записи и не перезаписывает существующие.\n"
            "Добавляй факты, которые ассистент должен учитывать в новых чатах. "
            "Проверка дубликатов удаляет только точные повторы; похожие записи не трогает."
        )
        intro.setWordWrap(True)
        intro.setObjectName("dialogDescription")
        layout.addWidget(intro)

        self.list = QListWidget()
        layout.addWidget(self.list, 1)

        backup_buttons = QHBoxLayout()
        self.import_btn = QPushButton("Импортировать")
        self.export_btn = QPushButton("Экспортировать")
        backup_buttons.addWidget(self.import_btn)
        backup_buttons.addWidget(self.export_btn)
        backup_buttons.addStretch(1)
        layout.addLayout(backup_buttons)

        buttons = QHBoxLayout()
        self.add_btn = QPushButton("Добавить")
        self.edit_btn = QPushButton("Изменить")
        self.delete_btn = QPushButton("Удалить")
        self.dedupe_btn = QPushButton("Проверить дубликаты")
        save_btn = QPushButton("Сохранить")
        save_btn.setProperty("primary", True)
        cancel_btn = QPushButton("Отмена")
        for b in (self.add_btn, self.edit_btn, self.delete_btn, self.dedupe_btn):
            buttons.addWidget(b)
        buttons.addStretch(1)
        buttons.addWidget(cancel_btn)
        buttons.addWidget(save_btn)
        layout.addLayout(buttons)

        self.import_btn.clicked.connect(self.import_backup)
        self.export_btn.clicked.connect(self.export_backup)
        self.add_btn.clicked.connect(self.add_item)
        self.edit_btn.clicked.connect(self.edit_item)
        self.delete_btn.clicked.connect(self.delete_item)
        self.dedupe_btn.clicked.connect(self.check_duplicates)
        save_btn.clicked.connect(self.accept)
        cancel_btn.clicked.connect(self.reject)
        self.refresh()

    def refresh(self):
        self.list.clear()
        needle = self.search_edit.text().strip().casefold()
        category = self.category_filter.currentText()
        for index, row in enumerate(self.rows):
            if category != "Все категории" and row.get("category") != category:
                continue
            haystack = (row.get("category", "") + " " + row.get("content", "")).casefold()
            if needle and needle not in haystack:
                continue
            updated = row.get("updated_at", "")
            suffix = f"  ·  обновлено: {updated.replace('T', ' ')[:16]}" if updated else ""
            item = QListWidgetItem(f"{row['category']} · {row['content']}{suffix}")
            item.setData(Qt.UserRole, index)
            self.list.addItem(item)

    def export_backup(self):
        default_name = "my-ai-assistant-memory-" + datetime.now().strftime("%Y%m%d") + ".json"
        path, _ = QFileDialog.getSaveFileName(self, "Экспорт долговременной памяти", default_name, "Резервная копия памяти (*.json)")
        if not path:
            return
        try:
            from pathlib import Path
            save_memory_backup(path, self.rows)
        except OSError as exc:
            QMessageBox.critical(self, "Ошибка экспорта", f"Не удалось сохранить копию памяти:\n{exc}")
            return
        exported_count = sum(1 for row in self.rows if str(row.get("content", "")).strip())
        QMessageBox.information(self, "Экспорт завершён", f"Сохранено записей: {exported_count}.")

    def import_backup(self):
        path, _ = QFileDialog.getOpenFileName(self, "Импорт долговременной памяти", "", "Резервная копия памяти (*.json)")
        if not path:
            return
        try:
            from pathlib import Path
            with Path(path).open("rb") as backup_file:
                imported = parse_memory_backup(backup_file.read(5 * 1024 * 1024 + 1))
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, "Не удалось импортировать память", str(exc))
            return
        merged, added = merge_memory_backup(self.rows, imported)
        skipped = len(imported) - added
        answer = QMessageBox.question(
            self, "Импорт памяти",
            f"В файле уникальных записей: {len(imported)}.\nДобавится: {added}. Уже существующих пропущено: {skipped}.\n\n"
            "Продолжить? Существующие записи не будут перезаписаны.",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        if answer != QMessageBox.Yes:
            return
        self.rows = merged
        for category in sorted({row.get("category", "Общее") for row in imported}):
            if self.category_filter.findText(category) < 0:
                self.category_filter.addItem(category)
        self.refresh()
        QMessageBox.information(self, "Импорт завершён", f"Добавлено записей: {added}.")

    def add_item(self):
        content, ok = QInputDialog.getMultiLineText(self, "Новая запись", "Что нужно запомнить:")
        if ok and content.strip():
            category, ok2 = QInputDialog.getText(
                self, "Категория", "Категория (например: обо мне, проект, предпочтения):", text="Общее"
            )
            if ok2:
                chosen_category = category.strip() or "Общее"
                self.rows.append({"id": None, "category": chosen_category, "content": content.strip(), "source": "manual"})
                if self.category_filter.findText(chosen_category) < 0:
                    self.category_filter.addItem(chosen_category)
                self.refresh()

    def edit_item(self):
        item = self.list.currentItem()
        if not item:
            return
        idx = item.data(Qt.UserRole)
        if idx is None or idx >= len(self.rows):
            return
        row = self.rows[idx]
        content, ok = QInputDialog.getMultiLineText(self, "Изменить запись", "Содержание:", row['content'])
        if not ok or not content.strip():
            return
        category, ok2 = QInputDialog.getText(self, "Категория", "Категория:", text=row['category'])
        if not ok2:
            return
        row['content'] = content.strip()
        row['category'] = category.strip() or "Общее"
        if self.category_filter.findText(row['category']) < 0:
            self.category_filter.addItem(row['category'])
        row['updated_at'] = datetime.now().isoformat(timespec="seconds")
        self.refresh()

    def check_duplicates(self):
        groups = find_duplicate_groups(self.rows)
        if not groups:
            QMessageBox.information(
                self, "Проверка памяти",
                "Точных дубликатов не найдено. Похожие, но не идентичные записи не удалялись."
            )
            return
        count = sum(len(group) - 1 for group in groups)
        answer = QMessageBox.question(
            self, "Найдены дубликаты",
            f"Найдено групп: {len(groups)}\nПовторных записей: {count}.\n\n"
            "Объединить только точные дубликаты? Содержание уникальных записей останется без изменений.",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        if answer != QMessageBox.Yes:
            return
        self.rows, removed = dedupe_memory_rows(self.rows)
        self.refresh()
        QMessageBox.information(self, "Готово", f"Объединено повторных записей: {removed}.")

    def delete_item(self):
        item = self.list.currentItem()
        if not item:
            return
        idx = item.data(Qt.UserRole)
        if idx is None or idx >= len(self.rows):
            return
        del self.rows[idx]
        self.refresh()
