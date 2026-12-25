"""Фоновый запуск системной диагностики."""

from PySide6.QtCore import QThread, Signal

from ..core.diagnostics import run_diagnostics


class DiagnosticsWorker(QThread):
    completed = Signal(list)
    failed = Signal(str)

    def __init__(self, *, ollama_url, selected_model, db_path,
                 appdata_dir, data_dir, app_dir, parent=None):
        super().__init__(parent)
        self.ollama_url = str(ollama_url)
        self.selected_model = str(selected_model or "")
        self.db_path = str(db_path)
        self.appdata_dir = str(appdata_dir)
        self.data_dir = str(data_dir)
        self.app_dir = str(app_dir)

    def run(self):
        try:
            results = run_diagnostics(
                ollama_url=self.ollama_url,
                selected_model=self.selected_model,
                db_path=self.db_path,
                appdata_dir=self.appdata_dir,
                data_dir=self.data_dir,
                app_dir=self.app_dir,
            )
            self.completed.emit(results)
        except Exception as exc:
            self.failed.emit(str(exc))
