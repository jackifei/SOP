from __future__ import annotations

import math

import cv2

from PyQt6.QtCore import QThread, pyqtSignal


class UsbCameraDriver:
    """基于 OpenCV 的 USB 相机驱动。

    只负责 USB 相机的枚举、打开、关闭和取帧；
    相机管理页通过该驱动显示画面。
    """

    def __init__(self) -> None:
        self._capture: cv2.VideoCapture | None = None
        self.device_id: int | None = None

    @staticmethod
    def enumerate_devices(max_index: int = 6) -> list[dict]:
        devices: list[dict] = []
        for index in range(max_index):
            capture = cv2.VideoCapture(index, cv2.CAP_DSHOW)
            if capture.isOpened():
                devices.append({"id": index, "name": f"USB Camera {index}"})
            capture.release()
        return devices

    def open(self, device_id: int) -> bool:
        self.close()
        self._capture = cv2.VideoCapture(device_id, cv2.CAP_DSHOW)
        if not self._capture.isOpened():
            self._capture.release()
            self._capture = None
            return False
        self.device_id = device_id
        # 尽量把驱动缓冲设为 1，减少拍照时取到旧帧的概率。
        self._capture.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        return True

    def close(self) -> None:
        if self._capture is not None:
            self._capture.release()
        self._capture = None
        self.device_id = None

    def is_opened(self) -> bool:
        return self._capture is not None and self._capture.isOpened()

    def read_frame(self):
        if not self.is_opened():
            return None
        ok, frame = self._capture.read()
        return frame if ok else None

    def capture_frame(self):
        """取当前帧：先丢弃积压的旧帧，再返回最近一帧。"""
        if not self.is_opened():
            return None
        # 连续读取几次并保留最后一帧，相当于清空相机缓冲，避免拿到上一帧。
        frame = None
        for _ in range(5):
            ok, current = self._capture.read()
            if ok:
                frame = current
        return frame

    def set_exposure(self, milliseconds: float) -> bool:
        """设置曝光时间（毫秒）。

        USB（DirectShow）相机的 CAP_PROP_EXPOSURE 通常以“2 的指数”表示秒，
        即 曝光秒 = 2 ** value，因此这里把毫秒换算成 value = log2(毫秒 / 1000)。
        插入点：如果具体相机 SDK 使用毫秒或微秒直传，只需替换下面的换算公式。
        """
        if not self.is_opened():
            return False
        # 先关闭自动曝光，否则手动曝光值会被相机的自动曝光覆盖，设置不生效。
        self._capture.set(cv2.CAP_PROP_AUTO_EXPOSURE, 0)
        seconds = max(float(milliseconds), 0.000001) / 1000.0
        value = math.log2(seconds)
        return bool(self._capture.set(cv2.CAP_PROP_EXPOSURE, value))

    def get_exposure(self) -> float | None:
        """读取曝光时间并换算为毫秒。"""
        if not self.is_opened():
            return None
        value = self._capture.get(cv2.CAP_PROP_EXPOSURE)
        if value is None:
            return None
        try:
            value = float(value)
        except (TypeError, ValueError):
            return None
        # 秒 = 2 ** value，再换算为毫秒。
        return (2.0 ** value) * 1000.0


class UsbCameraCaptureThread(QThread):
    """独立采集线程。

    通过 frame_ready 信号把 OpenCV 图像帧发送到 Qt 主线程。
    """

    frame_ready = pyqtSignal(object)

    def __init__(self, driver: UsbCameraDriver, parent=None) -> None:
        super().__init__(parent)
        self.driver = driver
        self._running = False

    def run(self) -> None:
        self._running = True
        while self._running and self.driver.is_opened():
            frame = self.driver.read_frame()
            if frame is not None:
                self.frame_ready.emit(frame)
            self.msleep(1)

    def stop(self) -> None:
        self._running = False
