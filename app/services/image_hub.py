from __future__ import annotations

from PyQt6.QtCore import QObject, pyqtSignal
from PyQt6.QtGui import QPixmap


class ImageHub(QObject):
    """跨页面共享当前相机/本地图像。"""

    image_changed = pyqtSignal(object)
    frame_changed = pyqtSignal(object)

    def __init__(self) -> None:
        super().__init__()
        self._pixmap: QPixmap | None = None
        self._frame = None

    def set_pixmap(self, pixmap: QPixmap) -> None:
        self._pixmap = pixmap
        self.image_changed.emit(pixmap)

    def set_frame(self, frame, pixmap: QPixmap) -> None:
        """同时发布原始 BGR 帧和对应的 QPixmap。"""
        self._frame = frame
        self._pixmap = pixmap
        self.frame_changed.emit(frame)
        self.image_changed.emit(pixmap)

    def current_pixmap(self) -> QPixmap | None:
        return self._pixmap

    def current_frame(self):
        return self._frame


image_hub = ImageHub()
