from __future__ import annotations

import pyqtgraph as pg

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QSpinBox,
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


class TrainingPage(BasePage):
    """训练页：配置超参数并训练 SOPNet 时序模型，展示训练曲线。"""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(
            "训练",
            "配置参数并训练 SOPNet 时序模型。",
            parent,
        )
        self._build_ui()
        self.set_result("检测结果：未开始训练")
        self.set_tip("操作提示：默认参数即可，点击开始训练。")

    def _build_ui(self) -> None:
        top = QHBoxLayout()

        param_box = QGroupBox("训练参数")
        param_layout = QVBoxLayout(param_box)
        self.epoch_spin = QSpinBox()
        self.epoch_spin.setRange(1, 1000)
        self.epoch_spin.setValue(200)
        self.lr_spin = QDoubleSpinBox()
        self.lr_spin.setDecimals(5)
        self.lr_spin.setRange(0.00001, 0.1)
        self.lr_spin.setValue(0.001)
        self.batch_spin = QSpinBox()
        self.batch_spin.setRange(1, 256)
        self.batch_spin.setValue(32)
        self.seq_spin = QSpinBox()
        self.seq_spin.setRange(8, 512)
        self.seq_spin.setValue(64)
        self.device_combo = QComboBox()
        self.device_combo.addItems(["CPU", "CUDA（若可用）"])
        start_button = QPushButton("开始训练")
        stop_button = QPushButton("停止")

        param_layout.addWidget(QLabel("训练轮数"))
        param_layout.addWidget(self.epoch_spin)
        param_layout.addWidget(QLabel("学习率"))
        param_layout.addWidget(self.lr_spin)
        param_layout.addWidget(QLabel("批次大小"))
        param_layout.addWidget(self.batch_spin)
        param_layout.addWidget(QLabel("序列长度(帧)"))
        param_layout.addWidget(self.seq_spin)
        param_layout.addWidget(QLabel("计算设备"))
        param_layout.addWidget(self.device_combo)
        param_layout.addWidget(start_button)
        param_layout.addWidget(stop_button)
        param_layout.addStretch(1)
        top.addWidget(param_box)

        curve_box = QGroupBox("训练曲线")
        curve_layout = QVBoxLayout(curve_box)
        self.curve = pg.PlotWidget()
        self.curve.setBackground("#1e1e1e")
        self.curve.setLabel("left", "Loss")
        self.curve.setLabel("bottom", "Epoch")
        self.curve.showGrid(x=True, y=True, alpha=0.2)
        self.loss_curve = self.curve.plot(pen=pg.mkPen("#4ec9b0", width=2), name="loss")
        curve_layout.addWidget(self.curve, 1)
        self.metric_label = QLabel("指标：--")
        curve_layout.addWidget(self.metric_label)
        top.addWidget(curve_box, 1)
        self.add_layout_to_content(top, stretch=1)

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.add_to_content(self.progress)

        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumBlockCount(2000)
        self.add_to_content(self.log, stretch=1)

        # 插入点：models/trainer.py 后台线程训练，信号回传 loss 曲线与指标。
        start_button.clicked.connect(self._start)
        stop_button.clicked.connect(self._stop)

    def _start(self) -> None:
        self.progress.setValue(0)
        self.log.appendPlainText("开始训练（模拟）……")
        self.set_result("检测结果：训练中")

    def _stop(self) -> None:
        self.log.appendPlainText("训练已停止。")

    # 插入点：训练配置持久化、曲线数据刷新、模型权重保存。


if __name__ == "__main__":
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from app.standalone import run_page

    raise SystemExit(run_page(sys.modules[__name__].TrainingPage))
