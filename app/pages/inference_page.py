from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QFileDialog,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSplitter,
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


class InferencePage(BasePage):
    """推理/预测页：加载新视频逐帧识别步骤，展示结果并可导出 SOP 报告。"""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(
            "推理/预测",
            "对新视频做逐帧步骤识别并导出 SOP 报告。",
            parent,
        )
        self._build_ui()
        self.set_result("检测结果：未加载模型")
        self.set_tip("操作提示：加载模型与视频后，点击开始推理。")

    def _build_ui(self) -> None:
        control_box = QGroupBox("推理控制")
        control_layout = QHBoxLayout(control_box)
        open_video_button = QPushButton("打开视频")
        load_model_button = QPushButton("加载模型")
        start_button = QPushButton("开始推理")
        stop_button = QPushButton("停止")
        report_button = QPushButton("导出 SOP 报告")
        control_layout.addWidget(open_video_button)
        control_layout.addWidget(load_model_button)
        control_layout.addWidget(start_button)
        control_layout.addWidget(stop_button)
        control_layout.addWidget(report_button)
        control_layout.addStretch(1)
        self.add_to_content(control_box)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        self.video_label = QLabel("视频画面 + 叠加渲染\n\n（插入点：逐帧识别结果叠加显示）")
        self.video_label.setObjectName("imageView")
        self.video_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.video_label.setMinimumSize(480, 320)
        splitter.addWidget(self.video_label)

        result_box = QGroupBox("识别结果")
        result_layout = QVBoxLayout(result_box)
        self.result_table = QTableWidget(0, 3)
        self.result_table.setHorizontalHeaderLabels(["步骤", "起止时间", "置信度"])
        self.result_table.horizontalHeader().setStretchLastSection(True)
        self.result_table.setAlternatingRowColors(True)
        self.result_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        result_layout.addWidget(self.result_table, 1)
        self.bias_label = QLabel("偏差检测：--")
        result_layout.addWidget(self.bias_label)
        splitter.addWidget(result_box)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 2)
        self.add_to_content(splitter, stretch=1)

        # 插入点：models/inference.py 逐帧推理、后处理、偏差检测、报告导出在此接入。
        open_video_button.clicked.connect(self._open_video)
        load_model_button.clicked.connect(self._load_model)
        start_button.clicked.connect(self._start)
        stop_button.clicked.connect(self._stop)
        report_button.clicked.connect(self._export_report)

    def _open_video(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "选择视频", "", "视频文件 (*.mp4 *.avi *.mov *.mkv)")
        if path:
            self.set_result(f"检测结果：已加载视频 {path}")

    def _load_model(self) -> None:
        self.set_result("检测结果：已加载模型（模拟）")

    def _start(self) -> None:
        self.result_table.setRowCount(0)
        self.bias_label.setText("偏差检测：推理中……")

    def _stop(self) -> None:
        self.bias_label.setText("偏差检测：已停止")

    def _export_report(self) -> None:
        self.set_tip("操作提示：报告导出（Jinja2 → HTML/PDF）尚未接入。")

    # 插入点：推理结果数据模型、叠加渲染、SOP 报告生成。


if __name__ == "__main__":
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from app.standalone import run_page

    raise SystemExit(run_page(sys.modules[__name__].InferencePage))
