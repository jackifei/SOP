from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QComboBox,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

if __package__ in (None, ""):
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from app.pages.base_page import BasePage
else:
    from .base_page import BasePage


class FeatureExtractionPage(BasePage):
    """特征提取页：批量运行零件检测/姿态/手部，产出逐帧特征 NPZ。"""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(
            "特征提取",
            "批量提取零件/骨架/手部特征并序列化为 NPZ。",
            parent,
        )
        self._build_ui()
        self._populate_demo()
        self.set_result("检测结果：待提取")
        self.set_tip("操作提示：选择模型与采样帧率后，点击开始提取。")

    def _build_ui(self) -> None:
        config_box = QGroupBox("提取配置")
        config_layout = QHBoxLayout(config_box)
        self.part_model_combo = QComboBox()
        self.part_model_combo.addItems(["YOLOv26-n", "YOLOv26-s", "YOLOv26-m"])
        self.pose_model_combo = QComboBox()
        self.pose_model_combo.addItems(["YOLOv26-pose"])
        self.hand_model_combo = QComboBox()
        self.hand_model_combo.addItems(["MediaPipe Hands"])
        self.fps_spin = QSpinBox()
        self.fps_spin.setRange(1, 30)
        self.fps_spin.setValue(2)
        start_button = QPushButton("开始提取")
        stop_button = QPushButton("停止")
        config_layout.addWidget(QLabel("零件检测"))
        config_layout.addWidget(self.part_model_combo)
        config_layout.addWidget(QLabel("人体姿态"))
        config_layout.addWidget(self.pose_model_combo)
        config_layout.addWidget(QLabel("手部"))
        config_layout.addWidget(self.hand_model_combo)
        config_layout.addWidget(QLabel("采样帧率"))
        config_layout.addWidget(self.fps_spin)
        config_layout.addWidget(start_button)
        config_layout.addWidget(stop_button)
        config_layout.addStretch(1)
        self.add_to_content(config_box)

        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["视频", "状态", "特征文件"])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setAlternatingRowColors(True)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.add_to_content(self.table, stretch=1)

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.add_to_content(self.progress)

        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumBlockCount(2000)
        self.add_to_content(self.log, stretch=1)

        # 插入点：调用 core/features.py 批量提取，后台 QThread 回传进度与日志。
        start_button.clicked.connect(self._start)
        stop_button.clicked.connect(self._stop)

    def _populate_demo(self) -> None:
        self.table.setRowCount(0)
        for name in ("阀体装配_取阀体_01.mp4", "阀体装配_拧紧螺丝_03.mp4"):
            row = self.table.rowCount()
            self.table.insertRow(row)
            for column, value in enumerate((name, "待提取", "--")):
                item = QTableWidgetItem(value)
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.table.setItem(row, column, item)

    def _start(self) -> None:
        self.progress.setValue(0)
        self.log.appendPlainText("开始提取（模拟）……")
        self.set_result("检测结果：特征提取中")

    def _stop(self) -> None:
        self.log.appendPlainText("提取已停止。")

    # 插入点：特征提取任务队列、进度信号、NPZ 写入与统计量更新。


if __name__ == "__main__":
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from app.standalone import run_page

    raise SystemExit(run_page(sys.modules[__name__].FeatureExtractionPage))
