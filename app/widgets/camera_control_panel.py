from __future__ import annotations

import time

import cv2
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QImage, QPixmap
from PyQt6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

if __package__ in (None, ""):
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from app.services.image_hub import image_hub
    from app.services.config_service import ConfigService
    from drivers.camera.usb_camera import UsbCameraCaptureThread, UsbCameraDriver
else:
    from ..services.image_hub import image_hub
    from ..services.config_service import ConfigService
    from drivers.camera.usb_camera import UsbCameraCaptureThread, UsbCameraDriver


class CameraControlPanel(QWidget):
    """相机控制面板。

    集中处理相机枚举、打开/关闭、预览/拍照、曝光设置与配置保存；
    采集到的图像通过 ImageHub 同步到运行看板和流程编辑的 ROI 区。
    """

    camera_metrics_changed = pyqtSignal(dict)
    status_changed = pyqtSignal(str)
    tip_changed = pyqtSignal(str)
    center_cross_requested = pyqtSignal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.config_service = ConfigService()
        self.camera_opened = False
        self.usb_driver = UsbCameraDriver()
        self.capture_thread: UsbCameraCaptureThread | None = None
        self._fps_window_start = time.perf_counter()
        self._fps_frame_count = 0
        self._build_ui()
        self._load_config()
        self._set_result("检测结果：相机未连接")

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        control_group = QGroupBox("相机控制")
        control_form = QFormLayout(control_group)
        control_form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)

        self.driver_combo = QComboBox()
        self.driver_combo.addItems(["DirectShow", "Basler Pylon", "HIKVISION SDK", "GigE Vision"])

        self.camera_list_combo = QComboBox()
        self.camera_list_combo.setStyleSheet(
            "QComboBox { background-color: #123a56; color: #ffffff; border: 2px solid #4ec9b0; border-radius: 4px; padding: 4px 8px; font-weight: 600; }"
        )
        self.enumerate_button = QPushButton("枚举相机")

        self.open_camera_button = QPushButton("打开相机")
        self.open_camera_button.setCheckable(True)

        control_form.addRow("驱动选择", self.driver_combo)
        control_form.addRow("相机列表", self.camera_list_combo)
        control_form.addRow("", self.enumerate_button)
        control_form.addRow("", self.open_camera_button)

        preview_buttons = QHBoxLayout()
        self.start_preview_button = QPushButton("开始预览")
        self.stop_preview_button = QPushButton("停止预览")
        self.capture_button = QPushButton("拍照")
        preview_buttons.addWidget(self.start_preview_button)
        preview_buttons.addWidget(self.stop_preview_button)
        preview_buttons.addWidget(self.capture_button)
        preview_container = QWidget()
        preview_container.setLayout(preview_buttons)
        control_form.addRow("", preview_container)
        layout.addWidget(control_group)

        image_buttons = QHBoxLayout()
        self.open_local_image_button = QPushButton("打开本地图像")
        self.center_cross_button = QPushButton("十字线居中")
        image_buttons.addWidget(self.open_local_image_button)
        image_buttons.addWidget(self.center_cross_button)
        image_buttons.addStretch(1)
        image_buttons_container = QWidget()
        image_buttons_container.setLayout(image_buttons)
        layout.addWidget(image_buttons_container)

        param_group = QGroupBox("相机参数")
        param_form = QFormLayout(param_group)
        param_form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)

        # 相机参数只保留曝光时间，单位为毫秒（ms）。
        # USB 相机的原生曝光值（DirectShow 为 2 的指数）由驱动自动换算。
        self.exposure_spin = QDoubleSpinBox()
        self.exposure_spin.setRange(0.001, 1000.0)
        self.exposure_spin.setDecimals(3)
        self.exposure_spin.setSingleStep(1.0)
        self.exposure_spin.setValue(15.0)
        self.exposure_spin.setSuffix(" ms")
        param_form.addRow("曝光时间", self.exposure_spin)

        exposure_buttons = QHBoxLayout()
        self.set_exposure_button = QPushButton("设置曝光")
        self.read_exposure_button = QPushButton("读取曝光")
        exposure_buttons.addWidget(self.set_exposure_button)
        exposure_buttons.addWidget(self.read_exposure_button)
        exposure_buttons.addStretch(1)
        exposure_buttons_container = QWidget()
        exposure_buttons_container.setLayout(exposure_buttons)
        param_form.addRow("", exposure_buttons_container)
        layout.addWidget(param_group)

        self.save_button = QPushButton("保存相机配置")
        layout.addWidget(self.save_button)

        layout.addStretch(1)

        self.enumerate_button.clicked.connect(self._enumerate_cameras)
        self.open_camera_button.clicked.connect(self._toggle_camera)
        self.start_preview_button.clicked.connect(self._start_preview)
        self.stop_preview_button.clicked.connect(self._stop_preview)
        self.capture_button.clicked.connect(self._capture)
        self.open_local_image_button.clicked.connect(self._open_local_image)
        self.center_cross_button.clicked.connect(self.center_cross_requested)
        self.set_exposure_button.clicked.connect(self._set_exposure)
        self.read_exposure_button.clicked.connect(self._read_exposure)
        self.save_button.clicked.connect(self.save_config)

    def _set_result(self, text: str) -> None:
        self.status_changed.emit(text)

    def _set_tip(self, text: str) -> None:
        self.tip_changed.emit(text)

    def _is_usb_camera(self) -> bool:
        """通过驱动选择判断相机类型：DirectShow 对应 USB，其余为 GIGE/工业相机。"""
        return self.driver_combo.currentText() == "DirectShow"

    def _enumerate_cameras(self) -> None:
        # 插入点：接入具体相机 SDK 后，替换为真实设备枚举逻辑。
        driver = self.driver_combo.currentText()
        self.camera_list_combo.clear()
        if self._is_usb_camera():
            devices = self.usb_driver.enumerate_devices()
            for device in devices:
                self.camera_list_combo.addItem(device["name"], device["id"])
            self._set_result(f"检测结果：已枚举 {len(devices)} 台 USB 相机")
        else:
            demo_cameras = [f"{driver} / CAM-00{index + 1}" for index in range(3)]
            self.camera_list_combo.addItems(demo_cameras)
            self._set_result(f"检测结果：已枚举 {len(demo_cameras)} 台相机（{driver}）")

    def _toggle_camera(self, checked: bool) -> None:
        self.camera_opened = checked
        self.open_camera_button.setText("关闭相机" if checked else "打开相机")
        camera = self.camera_list_combo.currentText() or "未选择"
        if checked and self._is_usb_camera():
            device_id = self.camera_list_combo.currentData()
            if device_id is None:
                self._set_result("检测结果：未选择 USB 相机")
                self.open_camera_button.setChecked(False)
                return
            ok = self.usb_driver.open(int(device_id))
            if not ok:
                self._set_result("检测结果：USB 相机打开失败")
                self.open_camera_button.setChecked(False)
                return
            # 打开相机后立即应用一次当前曝光设置。
            self.usb_driver.set_exposure(self.exposure_spin.value())
            self._set_result(
                f"检测结果：USB 相机 {camera} 已打开，"
                f"曝光已设置为 {self.exposure_spin.value():.3f} ms"
            )
        else:
            self._stop_preview()
            self.usb_driver.close()
            self._set_result(
                f"检测结果：相机 {camera} {'已打开' if checked else '已关闭'}"
            )
        if not checked:
            self._emit_camera_metrics(0, "--")

    def _open_local_image(self) -> None:
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "打开本地图像",
            "",
            "图像文件 (*.png *.jpg *.jpeg *.bmp *.tif *.tiff);;所有文件 (*.*)",
        )
        if not file_path:
            return
        pixmap = QPixmap(file_path)
        if pixmap.isNull():
            self._set_result("检测结果：本地图像打开失败")
            return
        self._stop_preview()
        frame = cv2.imread(file_path)
        if frame is not None:
            image_hub.set_frame(frame, pixmap)
        else:
            image_hub.set_pixmap(pixmap)
        self._emit_camera_metrics(0, f"{pixmap.width()}x{pixmap.height()}")
        self._set_result(f"检测结果：已打开本地图像 {file_path}")

    def _start_preview(self) -> None:
        if not self.usb_driver.is_opened():
            self._set_result("检测结果：请先打开 USB 相机")
            return
        self._stop_preview()
        self._fps_window_start = time.perf_counter()
        self._fps_frame_count = 0
        self.capture_thread = UsbCameraCaptureThread(self.usb_driver, self)
        self.capture_thread.frame_ready.connect(self._update_preview_frame)
        self.capture_thread.start()
        self._set_tip("操作提示：USB 相机预览已启动。")

    def _stop_preview(self) -> None:
        if self.capture_thread is not None:
            self.capture_thread.stop()
            self.capture_thread.wait(1000)
            self.capture_thread.deleteLater()
            self.capture_thread = None
        self._set_tip("操作提示：USB 相机预览已停止。")

    def _capture(self) -> None:
        self._stop_preview()
        frame = self.usb_driver.capture_frame()
        if frame is None:
            self._set_result("检测结果：拍照失败，相机未取到图像")
            return
        pixmap = self._frame_to_pixmap(frame)
        image_hub.set_frame(frame, pixmap)
        height, width = frame.shape[:2]
        self._emit_camera_metrics(1, f"{width}x{height}")
        self._set_result(f"检测结果：拍照完成，图像大小 {width}x{height}")

    def _update_preview_frame(self, frame) -> None:
        height, width = frame.shape[:2]
        pixmap = self._frame_to_pixmap(frame)
        image_hub.set_frame(frame, pixmap)

        # FPS 每 1 秒统计一次再更新状态栏，避免逐帧刷新导致数值跳动。
        self._fps_frame_count += 1
        now = time.perf_counter()
        elapsed = now - self._fps_window_start
        if elapsed >= 1.0:
            fps = self._fps_frame_count / elapsed if elapsed > 0 else 0.0
            self._fps_frame_count = 0
            self._fps_window_start = now
            self._emit_camera_metrics(round(fps, 1), f"{width}x{height}")

    @staticmethod
    def _frame_to_pixmap(frame) -> QPixmap:
        height, width = frame.shape[:2]
        qimage = QImage(
            frame.data, width, height, 3 * width, QImage.Format.Format_RGB888
        ).rgbSwapped().copy()
        return QPixmap.fromImage(qimage)

    def _emit_camera_metrics(self, fps: float, image_size: str) -> None:
        self.camera_metrics_changed.emit({"fps": fps, "image_size": image_size})

    def _set_exposure(self) -> None:
        """把界面上的曝光时间（ms）写入相机。"""
        milliseconds = self.exposure_spin.value()
        if self._is_usb_camera():
            if not self.usb_driver.is_opened():
                self._set_result("检测结果：请先打开 USB 相机再设置曝光")
                return
            if not self.usb_driver.set_exposure(milliseconds):
                self._set_result("检测结果：曝光设置失败，相机可能不支持该属性")
                return
            self._set_tip(
                f"操作提示：曝光已设置为 {milliseconds:.3f} ms，"
                f"如需查看相机实际值可点“读取曝光”。"
            )
            self._set_result(f"检测结果：曝光已设置 {milliseconds:.3f} ms")
            return
        # 插入点：GIGE 相机接入真实 SDK 后，在此调用对应曝光接口。
        self._set_tip(f"操作提示：GIGE 相机曝光设置（{milliseconds:.3f} ms）为模拟，待接入 SDK。")

    def _read_exposure(self) -> None:
        """从相机读取曝光时间并换算为 ms 显示。"""
        if self._is_usb_camera():
            if not self.usb_driver.is_opened():
                self._set_result("检测结果：请先打开 USB 相机再读取曝光")
                return
            milliseconds = self.usb_driver.get_exposure()
            if milliseconds is None:
                self._set_result("检测结果：读取曝光失败，相机可能不支持该属性")
                return
            self.exposure_spin.setValue(round(milliseconds, 3))
            self._set_tip(f"操作提示：已读取曝光时间 {milliseconds:.3f} ms。")
            self._set_result(f"检测结果：当前曝光时间 {milliseconds:.3f} ms")
            return
        self._set_tip("操作提示：GIGE 相机曝光读取为模拟，待接入 SDK。")

    def save_config(self) -> None:
        data = {
            "driver": self.driver_combo.currentText(),
            "camera": self.camera_list_combo.currentText(),
            "exposure_ms": self.exposure_spin.value(),
        }
        self.config_service.save_page_config("camera", data)
        self._set_tip("操作提示：相机配置已保存到 config/camera.yaml。")

    def _load_config(self) -> None:
        data = self.config_service.load_page_config("camera")
        if not data:
            return
        self.driver_combo.setCurrentText(str(data.get("driver", self.driver_combo.currentText())))
        exposure = data.get("exposure_ms")
        if exposure is None and "exposure" in data:
            # 兼容旧配置：旧字段 exposure 以微秒（us）存储，换算为毫秒。
            exposure = float(data["exposure"]) / 1000.0
        if exposure is not None:
            self.exposure_spin.setValue(float(exposure))

    def shutdown(self) -> None:
        """关闭预览线程，供宿主页面在退出时调用。"""
        self._stop_preview()
