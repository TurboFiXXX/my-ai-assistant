"""Диалог отображения и сохранения отчёта системной диагностики."""

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QDialog, QFileDialog, QHBoxLayout, QHeaderView, QLabel, QMessageBox,
    QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout,
)

from ..core.diagnostics import format_report
from .styles import dialog_stylesheet


class DiagnosticsDialog(QDialog):
    STATUS_COLORS = {
        "OK": "#238636",
        "WARNING": "#b78103",
        "ERROR": "#cf222e",
    }

    def __init__(self, parent=None, theme="dark"):
        super().__init__(parent)
        self.results = []
        self.setWindowTitle("Самодиагностика My AI Assistant")
        self.resize(900, 560)
        self.setStyleSheet(dialog_stylesheet(theme))

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 22)
        layout.setSpacing(14)

        title = QLabel("Самодиагностика")
        title.setObjectName("dialogTitle")
        layout.addWidget(title)

        description = QLabel("Результаты проверки компонентов приложения, подключения к моделям и локальных данных.")
        description.setWordWrap(True)
        description.setObjectName("dialogDescription")
        layout.addWidget(description)

        self.summary_label = QLabel("Диагностика выполняется…")
        self.summary_label.setWordWrap(True)
        self.summary_label.setObjectName("mutedLabel")
        layout.addWidget(self.summary_label)

        self.table = QTableWidget(0, 4, self)
        self.table.setHorizontalHeaderLabels(
            ["Проверка", "Статус", "Описание", "Рекомендация"]
        )
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.Stretch)
        header.setSectionResizeMode(3, QHeaderView.Stretch)
        self.table.setWordWrap(True)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        layout.addWidget(self.table)

        buttons = QHBoxLayout()
        self.save_button = QPushButton("Сохранить отчёт TXT")
        self.save_button.setProperty("primary", True)
        self.save_button.setEnabled(False)
        self.save_button.clicked.connect(self.save_report)
        buttons.addWidget(self.save_button)
        buttons.addStretch(1)

        close_button = QPushButton("Закрыть")
        close_button.clicked.connect(self.close)
        buttons.addWidget(close_button)
        layout.addLayout(buttons)

        self.setStyleSheet(dialog_stylesheet(theme))

    def set_results(self, results):
        self.results = list(results)
        self.table.setRowCount(len(self.results))
        counts = {"OK": 0, "WARNING": 0, "ERROR": 0}

        for row, result in enumerate(self.results):
            status = result.get("status", "ERROR")
            counts[status] = counts.get(status, 0) + 1
            values = (
                result.get("name", ""),
                status,
                result.get("description", ""),
                result.get("recommendation", "") or "Не требуется.",
            )
            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                if column == 1:
                    item.setForeground(QColor(self.STATUS_COLORS.get(status, "#808080")))
                self.table.setItem(row, column, item)

        self.summary_label.setText(
            "Проверки завершены: "
            f"OK — {counts['OK']}, WARNING — {counts['WARNING']}, "
            f"ERROR — {counts['ERROR']}."
        )
        self.save_button.setEnabled(bool(self.results))
        self.table.resizeRowsToContents()

    def save_report(self):
        if not self.results:
            return
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Сохранить диагностический отчёт",
            "MyAIAssistant_Diagnostics.txt",
            "Текстовые файлы (*.txt)",
        )
        if not path:
            return
        if not path.lower().endswith(".txt"):
            path += ".txt"
        try:
            with open(path, "w", encoding="utf-8", newline="\n") as report_file:
                report_file.write(format_report(self.results))
        except OSError as exc:
            QMessageBox.warning(
                self, "Ошибка сохранения", f"Не удалось сохранить отчёт:\n{exc}"
            )
            return
        QMessageBox.information(
            self, "Отчёт сохранён", f"Диагностический отчёт сохранён:\n{path}"
        )
