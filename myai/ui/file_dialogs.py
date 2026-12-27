"""Диалоги безопасного просмотра, создания и редактирования текстовых файлов."""

import os
import platform
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QPlainTextEdit, QListWidget, QListWidgetItem, QPushButton,
    QMessageBox, QFileDialog, QInputDialog,
)

from ..config import APP_DIR, DATA_DIR
from ..core.documents import (
    TEXT_EXTENSIONS, TEXT_FILE_MAX_BYTES, list_directory,
    read_text_file_preview, update_text_file_with_backup, write_new_text_file,
)
from ..core.text_utils import unified_diff_text
from .styles import dialog_stylesheet

_FILE_FILTER = (
    "Текстовые файлы (*.txt *.md *.py *.json *.yaml *.yml *.csv *.log *.ini *.xml *.html *.css *.js);;Все файлы (*.*)"
)


class SafeTextEditorDialog(QDialog):
    """Редактор текстовых файлов: новые без перезаписи; существующие — с .bak."""

    MAX_BYTES = TEXT_FILE_MAX_BYTES

    def __init__(self, parent=None, path=None, theme="dark"):
        super().__init__(parent)
        self.path = Path(path) if path else None
        self.setWindowTitle("Создать текстовый файл" if self.path is None else f"Редактировать: {self.path.name}")
        self.setMinimumSize(760, 580)
        self.setStyleSheet(dialog_stylesheet(theme))
        layout = QVBoxLayout(self)

        self.path_label = QLabel(str(self.path) if self.path else "Новый файл — место сохранения выберешь отдельно")
        layout.addWidget(self.path_label)
        self.editor = QPlainTextEdit()
        self.editor.setPlaceholderText("Введи или отредактируй содержимое файла…")
        layout.addWidget(self.editor, 1)
        if self.path:
            try:
                if self.path.stat().st_size > self.MAX_BYTES:
                    raise ValueError("Файл больше 2 МБ.")
                self.editor.setPlainText(self.path.read_text(encoding="utf-8", errors="strict"))
            except Exception as exc:
                QMessageBox.warning(self, "Не удалось открыть файл", str(exc))
                self.reject()
                return

        buttons = QHBoxLayout()
        save_btn = QPushButton("Сохранить")
        save_btn.setProperty("primary", True)
        save_btn.clicked.connect(self.save_file)
        cancel_btn = QPushButton("Отмена")
        cancel_btn.clicked.connect(self.reject)
        buttons.addStretch(1)
        buttons.addWidget(save_btn)
        buttons.addWidget(cancel_btn)
        layout.addLayout(buttons)

    def save_file(self):
        data = self.editor.toPlainText()
        if self.path is None:
            target, _ = QFileDialog.getSaveFileName(
                self, "Сохранить новый файл", str(Path.home() / "Новый файл.txt"), _FILE_FILTER
            )
            if not target:
                return
            try:
                write_new_text_file(target, data, self.MAX_BYTES)
            except FileExistsError:
                QMessageBox.warning(
                    self, "Перезапись запрещена",
                    "Файл с таким именем уже существует. Выбери другое имя, чтобы случайно не затереть данные."
                )
                return
            except ValueError as exc:
                QMessageBox.warning(self, "Слишком большой файл", str(exc))
                return
            except Exception as exc:
                QMessageBox.critical(self, "Ошибка сохранения", str(exc))
                return
            QMessageBox.information(self, "Создано", f"Новый файл сохранён:\n{target}")
            self.accept()
            return

        answer = QMessageBox.question(
            self, "Подтверждение изменения",
            f"Сохранить изменения в файл?\n\n{self.path}\n\nПеред сохранением будет создана резервная копия с расширением .bak.",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        if answer != QMessageBox.Yes:
            return
        try:
            backup = update_text_file_with_backup(self.path, data, self.MAX_BYTES)
        except FileExistsError as exc:
            QMessageBox.warning(self, "Резервная копия уже существует", str(exc) + "\nПовтори сохранение после ручной очистки.")
            return
        except (ValueError, FileNotFoundError) as exc:
            QMessageBox.warning(self, "Файл недоступен", str(exc))
            return
        except Exception as exc:
            QMessageBox.critical(self, "Ошибка сохранения", f"{exc}\n\nЕсли резервная копия уже создана, исходный файл не удаляй.")
            return
        QMessageBox.information(self, "Сохранено", f"Изменения сохранены.\nРезервная копия:\n{backup}")
        self.accept()


class FileChangeReviewDialog(QDialog):
    """Проверка результата ИИ перед созданием или изменением файла."""

    MAX_BYTES = TEXT_FILE_MAX_BYTES

    def __init__(self, parent, mode, target_path, proposed_text, original_text="", theme="dark"):
        super().__init__(parent)
        self.mode = mode
        self.target_path = Path(target_path) if target_path else None
        self.setWindowTitle("Проверка нового файла" if mode == "create" else "Проверка изменений файла")
        self.setMinimumSize(820, 650)
        self.setStyleSheet(dialog_stylesheet(theme))
        layout = QVBoxLayout(self)

        self.info = QLabel(
            (f"Будет создан файл: {self.target_path}\nПроверь и при необходимости исправь содержимое. "
             "После подтверждения файл будет сохранён автоматически." if mode == "create"
             else f"Файл: {self.target_path}\nПроверь предложенные изменения. Исходный файл пока не изменён.")
        )
        self.info.setWordWrap(True)
        layout.addWidget(self.info)

        if mode == "edit":
            layout.addWidget(QLabel("Различия относительно исходного файла:"))
            diff = unified_diff_text(original_text, proposed_text)
            self.diff_view = QPlainTextEdit()
            self.diff_view.setReadOnly(True)
            self.diff_view.setMaximumHeight(190)
            self.diff_view.setPlainText(diff or "Изменений нет.")
            layout.addWidget(self.diff_view)

        layout.addWidget(QLabel("Итоговое содержимое (можно отредактировать перед сохранением):"))
        self.editor = QPlainTextEdit()
        self.editor.setPlainText(proposed_text)
        layout.addWidget(self.editor, 1)

        buttons = QHBoxLayout()
        save_btn = QPushButton("Подтвердить и сохранить")
        save_btn.setProperty("primary", True)
        save_btn.clicked.connect(self.save_proposal)
        cancel_btn = QPushButton("Отмена")
        cancel_btn.clicked.connect(self.reject)
        buttons.addStretch(1)
        buttons.addWidget(save_btn)
        buttons.addWidget(cancel_btn)
        layout.addLayout(buttons)

    def save_proposal(self):
        data = self.editor.toPlainText()
        target = self.target_path
        if self.mode == "create":
            if target is None:
                name, ok = QInputDialog.getText(
                    self, "Имя нового файла", "Укажи имя файла (например, заметки.txt):",
                    QLineEdit.Normal, "новый_файл.txt"
                )
                if not ok or not name.strip():
                    return
                from ..config import USER_FILES_DIR
                target = USER_FILES_DIR / name.strip()
            if target.suffix.casefold() not in ComputerToolsDialog.TEXT_EXTENSIONS:
                QMessageBox.warning(self, "Формат не поддерживается", "Можно создавать только поддерживаемые текстовые форматы.")
                return
            try:
                write_new_text_file(target, data, self.MAX_BYTES)
            except FileExistsError as exc:
                QMessageBox.warning(self, "Файл уже существует", str(exc) + "\nУкажи другое имя.")
                return
            except ValueError as exc:
                QMessageBox.warning(self, "Слишком большой файл", str(exc))
                return
            except Exception as exc:
                QMessageBox.critical(self, "Ошибка создания", str(exc))
                return
        else:
            if not target or not target.is_file():
                QMessageBox.warning(self, "Файл недоступен", "Исходный файл не найден.")
                return
            try:
                update_text_file_with_backup(target, data, self.MAX_BYTES)
            except FileExistsError as exc:
                QMessageBox.warning(self, "Резервная копия уже существует", str(exc))
                return
            except (ValueError, FileNotFoundError) as exc:
                QMessageBox.warning(self, "Ошибка сохранения", str(exc))
                return
            except Exception as exc:
                QMessageBox.critical(self, "Ошибка сохранения", f"{exc}\nРезервная копия, если она создана, сохранена отдельно.")
                return
        QMessageBox.information(self, "Готово", f"Файл сохранён:\n{target}")
        self.accept()


class ComputerToolsDialog(QDialog):
    """Безопасные локальные инструменты: обзор системы и чтение выбранных файлов."""

    TEXT_EXTENSIONS = TEXT_EXTENSIONS

    def __init__(self, parent, theme="dark"):
        super().__init__(parent)
        self.setWindowTitle("Инструменты компьютера и файлы")
        self.setMinimumSize(720, 560)
        self.setStyleSheet(dialog_stylesheet(theme))
        self.theme = theme
        self.folder = None
        self.status_message = ""
        layout = QVBoxLayout(self)

        title = QLabel("Локальные инструменты")
        title.setObjectName("dialogTitle")
        layout.addWidget(title)

        self.system_info = QPlainTextEdit()
        self.system_info.setReadOnly(True)
        self.system_info.setMaximumHeight(105)
        self.system_info.setPlainText(
            f"ОС: {platform.platform()}\nКомпьютер: {platform.node()}\n"
            f"Процессор: {platform.processor() or 'не определён'}\n"
            f"Python: {platform.python_version()}\nПапка приложения: {APP_DIR}\nПапка данных: {DATA_DIR}"
        )
        layout.addWidget(self.system_info)

        row = QHBoxLayout()
        self.folder_label = QLabel("Папка не выбрана")
        self.choose_btn = QPushButton("Выбрать папку…")
        self.choose_btn.clicked.connect(self.choose_folder)
        row.addWidget(self.folder_label, 1)
        row.addWidget(self.choose_btn)
        layout.addLayout(row)

        self.filter_edit = QLineEdit()
        self.filter_edit.setPlaceholderText("Фильтр файлов по имени…")
        self.filter_edit.textChanged.connect(self.refresh_files)
        layout.addWidget(self.filter_edit)

        self.files = QListWidget()
        self.files.itemDoubleClicked.connect(self.preview_selected)
        layout.addWidget(self.files, 1)

        self.preview = QPlainTextEdit()
        self.preview.setReadOnly(True)
        self.preview.setPlaceholderText("Выбери текстовый файл и нажми «Предпросмотр». Файлы не изменяются.")
        layout.addWidget(self.preview, 2)

        buttons = QHBoxLayout()
        preview_btn = QPushButton("Предпросмотр")
        preview_btn.clicked.connect(self.preview_selected)
        explorer_btn = QPushButton("Открыть папку в Проводнике")
        explorer_btn.clicked.connect(self.open_folder)
        new_file_btn = QPushButton("Создать файл…")
        new_file_btn.clicked.connect(self.create_text_file)
        edit_file_btn = QPushButton("Редактировать выбранный")
        edit_file_btn.clicked.connect(self.edit_selected_file)
        close_btn = QPushButton("Закрыть")
        close_btn.clicked.connect(self.accept)
        for b in (preview_btn, new_file_btn, edit_file_btn, explorer_btn):
            buttons.addWidget(b)
        buttons.addStretch(1)
        buttons.addWidget(close_btn)
        layout.addLayout(buttons)

    def choose_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Выбери папку для просмотра", str(Path.home()))
        if folder:
            self.folder = Path(folder)
            self.folder_label.setText(str(self.folder))
            self.refresh_files()

    def refresh_files(self):
        self.files.clear()
        self.preview.clear()
        if not self.folder:
            return
        try:
            entries = list_directory(self.folder, name_filter=self.filter_edit.text())
        except Exception as exc:
            self.preview.setPlainText(f"Не удалось прочитать список: {exc}")
            return
        for path in entries:
            try:
                suffix = " [папка]" if path.is_dir() else f"  ({path.stat().st_size:,} байт)"
            except OSError:
                continue
            item = QListWidgetItem(path.name + suffix)
            item.setData(Qt.UserRole, str(path))
            self.files.addItem(item)

    def preview_selected(self, *_):
        item = self.files.currentItem()
        if not item:
            return
        path = Path(item.data(Qt.UserRole))
        if path.is_dir():
            self.preview.setPlainText("Это папка. Для просмотра её содержимого выбери её через «Выбрать папку…».")
            return
        if path.suffix.casefold() not in self.TEXT_EXTENSIONS:
            self.preview.setPlainText(
                "Предпросмотр доступен для текстовых файлов: TXT, MD, PY, JSON, YAML, CSV, LOG, INI, XML, HTML, CSS, JS."
            )
            return
        try:
            self.preview.setPlainText(read_text_file_preview(path))
        except Exception as exc:
            self.preview.setPlainText(f"Ошибка чтения файла: {exc}")

    def create_text_file(self):
        dialog = SafeTextEditorDialog(self, theme=self.theme)
        if dialog.exec() == QDialog.Accepted:
            self.refresh_files()

    def edit_selected_file(self):
        item = self.files.currentItem()
        if not item:
            QMessageBox.information(self, "Файл не выбран", "Сначала выбери текстовый файл в списке.")
            return
        path = Path(item.data(Qt.UserRole))
        if path.is_dir() or path.suffix.casefold() not in self.TEXT_EXTENSIONS:
            QMessageBox.warning(
                self, "Формат не поддерживается",
                "Редактирование доступно только для текстовых файлов: TXT, MD, PY, JSON, YAML, CSV, LOG, INI, XML, HTML, CSS, JS."
            )
            return
        dialog = SafeTextEditorDialog(self, path, theme=self.theme)
        if dialog.exec() == QDialog.Accepted:
            self.refresh_files()
            self.status_message = f"Файл обновлён: {path.name}"

    def open_folder(self):
        if not self.folder:
            QMessageBox.information(self, "Папка не выбрана", "Сначала выбери папку.")
            return
        if QMessageBox.question(self, "Подтверждение", f"Открыть папку в Проводнике?\n{self.folder}") == QMessageBox.Yes:
            try:
                os.startfile(str(self.folder))
            except Exception as exc:
                QMessageBox.warning(self, "Не удалось открыть папку", str(exc))
