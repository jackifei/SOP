"""可交互的帧显示画布：显示图像并支持鼠标拖拽绘制矩形框。

用于“零件标注”页：在抽出的帧上框出零件/工具。

使用方法：
    from app.widgets.frame_canvas import FrameCanvas

    canvas = FrameCanvas()
    canvas.set_pixmap(pixmap)                    # 设置当前帧
    canvas.set_boxes([{"label": "阀体", "x1": 10, "y1": 20, "x2": 80, "y2": 90}])
    canvas.box_drawn.connect(on_box)             # 画完一个框时回调，参数为图像像素坐标
"""

from __future__ import annotations

from PyQt6.QtCore import QRect, QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QPainter, QPen, QPixmap
from PyQt6.QtWidgets import QWidget


class FrameCanvas(QWidget):
    """带矩形框绘制的图像画布。

    鼠标按下并拖拽会绘制一个矩形，松开后通过 box_drawn 信号发出
    图像像素坐标 (x1, y1, x2, y2)，坐标已做归一化处理（x1<=x2, y1<=y2）。
    """

    box_drawn = pyqtSignal(int, int, int, int)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMouseTracking(True)
        self.setMinimumSize(320, 240)
        self._pixmap: QPixmap | None = None
        self._boxes: list[dict] = []
        self._drag_start: tuple[int, int] | None = None
        self._drag_current: tuple[int, int] | None = None

    # ------------------------------------------------------------------
    # 对外接口
    # ------------------------------------------------------------------
    def set_pixmap(self, pixmap: QPixmap | None) -> None:
        """设置当前显示的帧图像。"""
        self._pixmap = pixmap
        self._drag_start = None
        self._drag_current = None
        self.update()

    def set_boxes(self, boxes: list[dict]) -> None:
        """设置当前帧上已有的标注框列表。

        每个框为 dict：{"label": str, "x1": int, "y1": int, "x2": int, "y2": int}，
        坐标为图像像素坐标。
        """
        self._boxes = boxes
        self.update()

    # ------------------------------------------------------------------
    # 坐标换算
    # ------------------------------------------------------------------
    def _image_rect(self) -> QRectF | None:
        """计算图像在控件内“保持宽高比”居中后的显示区域。"""
        if self._pixmap is None or self._pixmap.isNull():
            return None
        pw, ph = self._pixmap.width(), self._pixmap.height()
        cw, ch = self.width(), self.height()
        if pw <= 0 or ph <= 0 or cw <= 0 or ch <= 0:
            return None
        scale = min(cw / pw, ch / ph)
        dw, dh = pw * scale, ph * scale
        ox, oy = (cw - dw) / 2, (ch - dh) / 2
        return QRectF(ox, oy, dw, dh)

    def _widget_to_image(self, pos) -> tuple[int, int] | None:
        """把控件坐标换算为图像像素坐标，落在图像外返回 None。"""
        rect = self._image_rect()
        if rect is None or self._pixmap is None:
            return None
        scale = rect.width() / self._pixmap.width()
        x = (pos.x() - rect.x()) / scale
        y = (pos.y() - rect.y()) / scale
        if x < 0 or y < 0 or x > self._pixmap.width() or y > self._pixmap.height():
            return None
        return int(x), int(y)

    # ------------------------------------------------------------------
    # 绘制
    # ------------------------------------------------------------------
    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#111111"))

        rect = self._image_rect()
        if self._pixmap is not None and rect is not None:
            painter.drawPixmap(rect.toRect(), self._pixmap)
            scale = rect.width() / self._pixmap.width()
            # 已确认的框：绿色
            pen = QPen(QColor("#4ec9b0"), 2)
            painter.setPen(pen)
            for box in self._boxes:
                bx = rect.x() + box["x1"] * scale
                by = rect.y() + box["y1"] * scale
                bw = (box["x2"] - box["x1"]) * scale
                bh = (box["y2"] - box["y1"]) * scale
                painter.drawRect(QRectF(bx, by, bw, bh))
                painter.drawText(QRectF(bx, by - 16, max(bw, 40), 16),
                                 Qt.AlignmentFlag.AlignLeft, str(box.get("label", "")))
            # 正在拖拽的框：黄色虚线
            if self._drag_start is not None and self._drag_current is not None:
                x1, y1 = self._drag_start
                x2, y2 = self._drag_current
                bx = rect.x() + min(x1, x2) * scale
                by = rect.y() + min(y1, y2) * scale
                bw = abs(x2 - x1) * scale
                bh = abs(y2 - y1) * scale
                drag_pen = QPen(QColor("#e5c07b"), 1.5, Qt.PenStyle.DashLine)
                painter.setPen(drag_pen)
                painter.drawRect(QRectF(bx, by, bw, bh))
        else:
            painter.setPen(QColor("#9d9d9d"))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "请先加载视频")

    # ------------------------------------------------------------------
    # 鼠标交互
    # ------------------------------------------------------------------
    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            pos = self._widget_to_image(event.position().toPoint())
            if pos is not None:
                self._drag_start = pos
                self._drag_current = pos
                self.update()

    def mouseMoveEvent(self, event) -> None:
        if self._drag_start is not None:
            self._drag_current = self._widget_to_image(event.position().toPoint())
            self.update()

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self._drag_start is not None:
            end = self._widget_to_image(event.position().toPoint())
            if end is not None:
                x1, y1 = self._drag_start
                x2, y2 = end
                self.box_drawn.emit(min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2))
            self._drag_start = None
            self._drag_current = None
            self.update()


__all__ = ["FrameCanvas"]
