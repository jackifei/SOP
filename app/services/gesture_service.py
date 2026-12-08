from __future__ import annotations

import sys
from pathlib import Path

import cv2
import numpy as np
from PyQt6.QtCore import QObject, pyqtSignal

try:
    import mediapipe as mp
except ImportError:  # 未安装 mediapipe 时优雅降级，识别功能置为不可用
    mp = None


# MediaPipe 手部 21 个关键点之间的骨架连线，作为 drawing_utils 不可用时的回退。
HAND_CONNECTIONS = (
    (0, 1), (1, 2), (2, 3), (3, 4),
    (0, 5), (5, 6), (6, 7), (7, 8),
    (0, 9), (9, 10), (10, 11), (11, 12),
    (0, 13), (13, 14), (14, 15), (15, 16),
    (0, 17), (17, 18), (18, 19), (19, 20),
    (5, 9), (9, 13), (13, 17),
)


class GestureService(QObject):
    """基于 MediaPipe 官方 Gesture Recognizer 的手势识别服务。

    官方例程（模型与调用方式）：
    https://github.com/google-ai-edge/mediapipe-samples/tree/main/examples/gesture_recognizer

    模型默认从项目根目录 assets/mediapipe/gesture_recognizer.task 加载；
    识别结果（手势名称与置信度）通过 gesture_changed 信号通知界面，
    process() 返回绘制了手部骨架的图像。
    """

    gesture_changed = pyqtSignal(dict)

    def __init__(self, model_path: Path | None = None, parent=None) -> None:
        super().__init__(parent)
        self._enabled = False
        self._recognizer = None
        self._frame_counter = 0
        self._model_path = model_path or self._default_model_path()
        if mp is not None and self._model_path.exists():
            try:
                self._recognizer = self._create_recognizer(self._model_path)
            except Exception as exc:  # 模型加载失败时保持不可用，不阻断主程序
                print(f"Gesture recognizer init failed: {exc}")
                self._recognizer = None

    @staticmethod
    def _default_model_path() -> Path:
        if getattr(sys, "frozen", False):
            return Path(sys.executable).resolve().parent / "assets" / "mediapipe" / "gesture_recognizer.task"
        return Path(__file__).resolve().parents[2] / "assets" / "mediapipe" / "gesture_recognizer.task"

    @staticmethod
    def _create_recognizer(model_path: Path):
        from mediapipe.tasks import python as mp_python
        from mediapipe.tasks.python import vision as mp_vision

        base_options = mp_python.BaseOptions(model_asset_path=str(model_path))
        options = mp_vision.GestureRecognizerOptions(
            base_options=base_options,
            running_mode=mp_vision.RunningMode.VIDEO,
            num_hands=2,
        )
        return mp_vision.GestureRecognizer.create_from_options(options)

    @property
    def available(self) -> bool:
        return self._recognizer is not None

    def set_enabled(self, enabled: bool) -> None:
        self._enabled = enabled

    def is_enabled(self) -> bool:
        return self._enabled

    def process(self, frame: np.ndarray) -> np.ndarray:
        """识别并绘制骨架；未启用或不可用时原样返回输入帧。"""
        if not self._enabled or self._recognizer is None or frame is None:
            return frame

        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        self._frame_counter += 1
        timestamp_ms = int(self._frame_counter * 33.33)
        result = self._recognizer.recognize_for_video(mp_image, timestamp_ms)

        annotated = frame.copy()
        self._draw_result(annotated, result)
        self._emit_result(result)
        return annotated

    def _draw_result(self, image_bgr: np.ndarray, result) -> None:
        rgb = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2RGB)
        try:
            mp_drawing = mp.solutions.drawing_utils
            mp_hands = mp.solutions.hands
            for hand_landmarks in result.hand_landmarks:
                mp_drawing.draw_landmarks(rgb, hand_landmarks, mp_hands.HAND_CONNECTIONS)
        except Exception:
            self._draw_landmarks_manual(rgb, result.hand_landmarks)
        image_bgr[...] = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
        self._draw_labels(image_bgr, result)

    @staticmethod
    def _draw_landmarks_manual(rgb: np.ndarray, hand_landmarks_list) -> None:
        height, width = rgb.shape[:2]
        for hand_landmarks in hand_landmarks_list:
            points = [(int(lm.x * width), int(lm.y * height)) for lm in hand_landmarks]
            for start, end in HAND_CONNECTIONS:
                cv2.line(rgb, points[start], points[end], (0, 255, 0), 2)
            for point in points:
                cv2.circle(rgb, point, 4, (255, 255, 255), -1)
                cv2.circle(rgb, point, 4, (0, 255, 0), 1)

    @staticmethod
    def _draw_labels(image_bgr: np.ndarray, result) -> None:
        height, width = image_bgr.shape[:2]
        for index, hand_landmarks in enumerate(result.hand_landmarks):
            gesture = ""
            if result.gestures and index < len(result.gestures) and result.gestures[index]:
                gesture = result.gestures[index][0].category_name
            if not gesture:
                continue
            xs = [lm.x for lm in hand_landmarks]
            ys = [lm.y for lm in hand_landmarks]
            x0 = max(0, int(min(xs) * width) - 20)
            y0 = max(20, int(min(ys) * height) - 20)
            cv2.putText(
                image_bgr, gesture, (x0, y0),
                cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2, cv2.LINE_AA,
            )

    def _emit_result(self, result) -> None:
        info: dict = {"hands": len(result.hand_landmarks or []), "gestures": []}
        for hand in result.gestures or []:
            if hand:
                top = hand[0]
                info["gestures"].append(
                    {"name": top.category_name, "score": round(float(top.score), 3)}
                )
        self.gesture_changed.emit(info)

    def shutdown(self) -> None:
        if self._recognizer is not None:
            try:
                self._recognizer.close()
            except Exception:
                pass
            self._recognizer = None
