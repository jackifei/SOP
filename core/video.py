"""视频读取工具（OpenCV）。

本模块只负责视频解码与取帧，不依赖任何 PyQt 控件，因此可以单独用命令行
或单元测试调用，也方便后续把“读帧”放到后台线程。

使用方法：
    from core.video import VideoReader

    reader = VideoReader("data/videos/01.mp4")
    print(reader.fps, reader.frame_count, reader.width, reader.height)

    frame = reader.read_frame(30)          # 读取第 30 帧（BGR, HxWx3）
    index, frame2 = reader.read_frame_at_seconds(3.5)  # 按秒取帧

    reader.release()                       # 用完释放

    也可用 with 语句自动释放：
    with VideoReader("data/videos/01.mp4") as reader:
        frame = reader.read_frame(0)
"""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np


class VideoReader:
    """基于 cv2.VideoCapture 的视频读取封装。

    主要属性：
        fps         帧率（读取不到时回退为 30.0）
        frame_count 总帧数
        width / height 分辨率
        duration    时长（秒）
    """

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self._cap = cv2.VideoCapture(str(self.path))
        if not self._cap.isOpened():
            raise FileNotFoundError(f"无法打开视频：{self.path}")

        # 部分视频元信息读取不到，做保守回退，避免除零。
        self.fps = float(self._cap.get(cv2.CAP_PROP_FPS) or 30.0)
        self.frame_count = int(self._cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        self.width = int(self._cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
        self.height = int(self._cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)

    @property
    def duration(self) -> float:
        """视频总时长（秒）。"""
        return self.frame_count / self.fps if self.fps else 0.0

    def read_frame(self, index: int) -> np.ndarray | None:
        """读取指定帧号的 BGR 图像，越界或读取失败返回 None。

        说明：这里每次 seek 后读取一帧，适合“随机跳转 + 单帧查看”；
        若后续需要连续顺序解码（实时播放），可改为按顺序 read() 以提升效率。
        """
        if index < 0 or index >= self.frame_count:
            return None
        self._cap.set(cv2.CAP_PROP_POS_FRAMES, index)
        ok, frame = self._cap.read()
        return frame if ok else None

    def read_frame_at_seconds(self, seconds: float) -> tuple[int, np.ndarray | None]:
        """按时间（秒）读取最近的帧，返回 (帧号, 图像)。"""
        index = min(self.frame_count - 1, max(0, int(round(seconds * self.fps))))
        return index, self.read_frame(index)

    def release(self) -> None:
        """释放底层视频资源，可重复调用。"""
        if self._cap is not None:
            self._cap.release()
            self._cap = None

    def __enter__(self) -> "VideoReader":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.release()


__all__ = ["VideoReader"]
