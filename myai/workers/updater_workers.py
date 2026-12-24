"""Фоновые воркеры проверки и загрузки обновлений."""

from PySide6.QtCore import QThread, Signal

from ..core.updater import check_latest_release, download_release


class ReleaseCheckWorker(QThread):
    finished_check = Signal(dict)
    failed = Signal(str)

    def run(self):
        try:
            self.finished_check.emit(check_latest_release())
        except Exception as exc:
            self.failed.emit(str(exc))


class UpdateDownloadWorker(QThread):
    finished_download = Signal(str, dict)
    failed = Signal(str)
    progress = Signal(int)

    def __init__(self, release):
        super().__init__()
        self.release = dict(release)

    def run(self):
        try:
            installer_path = download_release(self.release, self.progress.emit)
            self.finished_download.emit(str(installer_path), self.release)
        except Exception as exc:
            self.failed.emit(str(exc))
