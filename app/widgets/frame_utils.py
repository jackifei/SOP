"""视频帧与 Qt 图像之间的转换工具。

使用方法：
    from app.widgets.frame_utils import frame_to_pixmap
    pixmap = frame_to_pixmap(frame)   # frame 为 OpenCV BGR 图像
"""

from __future__ import annotations

import numpy as np
from PyQt6.QtGui import QImage, QPixmap


def frame_to_pixmap(frame: np.ndarray) -> QPixmap:
    """把 OpenCV 的 BGR 帧（HxWx3, uint8）转为 QPixmap。

    说明：cv2 读出的帧是 BGR 排列，Qt 期望 RGB，因此先按 RGB888 解释再 rgbSwapped()。
    """
    height, width = frame.shape[:2]
    qimage = QImage(
        frame.data,
        width,
        height,
        3 * width,
        QImage.Format.Format_RGB888,
    ).rgbSwapped().copy()
    return QPixmap.fromImage(qimage)


__all__ = ["frame_to_pixmap"]
