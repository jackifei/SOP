from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QComboBox,
    QCheckBox,
    QFileDialog,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QMessageBox,
    QPushButton,
    QSplitter,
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


class PartAnnotationPage(BasePage):
    """零件标注页：逐帧用矩形框标出零件/工具，供 YOLOv26 零件检测模型训练。"""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(
            "零件标注",
            "逐帧框选零件与工具，生成 YOLO 训练标注。",
            parent,
        )
        self._build_ui()
        self.set_result("检测结果：未加载视频")
        self.set_tip("操作提示：按 1~2 秒抽帧，逐帧框选零件并选择类别。")

    def _build_ui(self) -> None:
        control_box = QGroupBox("标注控制")
        control_layout = QHBoxLayout(control_box)
        open_button = QPushButton("打开视频")
        prev_button = QPushButton("上一帧")
        next_button = QPushButton("下一帧")
        self.frame_label = QLabel("当前帧：--")
        self.auto_check = QCheckBox("自动抽帧(1~2s)")
        self.auto_check.setChecked(True)
        self.part_combo = QComboBox()
        self.part_combo.addItems(["阀体", "O型圈", "螺丝", "扳手"])
        new_box_button = QPushButton("新建矩形框")
        pre_button = QPushButton("半自动预标注")
        save_button = QPushButton("保存标注")
        control_layout.addWidget(open_button)
        control_layout.addWidget(prev_button)
        control_layout.addWidget(next_button)
        control_layout.addWidget(self.frame_label)
        control_layout.addWidget(self.auto_check)
        control_layout.addWidget(self.part_combo)
        control_layout.addWidget(new_box_button)
        control_layout.addWidget(pre_button)
        control_layout.addWidget(save_button)
        self.add_to_content(control_box)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        self.image_label = QLabel("帧画面\n\n（插入点：抽帧显示 + 可拖拽矩形框/旋转矩形）")
        self.image_label.setObjectName("imageView")
        self.image_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.image_label.setMinimumSize(480, 320)
        splitter.addWidget(self.image_label)

        box_group = QGroupBox("当前帧标注框")
        box_layout = QVBoxLayout(box_group)
        self.box_list = QListWidget()
        delete_button = QPushButton("删除选中框")
        box_layout.addWidget(self.box_list, 1)
        box_layout.addWidget(delete_button)
        splitter.addWidget(box_group)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 2)
        self.add_to_content(splitter, stretch=1)

        # 插入点：抽帧、矩形/旋转矩形框绘制、YOLO 标签(TXT/JSON)写入在此接入。
        open_button.clicked.connect(self._open_video)
        prev_button.clicked.connect(lambda: self._move_frame(-1))
        next_button.clicked.connect(lambda: self._move_frame(1))
        new_box_button.clicked.connect(self._new_box)
        pre_button.clicked.connect(lambda: self._placeholder("半自动预标注"))
        save_button.clicked.connect(lambda: self._placeholder("保存标注"))
        delete_button.clicked.connect(self._delete_selected)

    def _open_video(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "选择视频", "", "视频文件 (*.mp4 *.avi *.mov *.mkv)")
        if path:
            self.set_result(f"检测结果：已加载 {path}")

    def _move_frame(self, delta: int) -> None:
        self.frame_label.setText(f"当前帧：{delta}（演示）")

    def _new_box(self) -> None:
        self.box_list.addItem(f"{self.part_combo.currentText()}：x,y,w,h（待绘制）")

    def _delete_selected(self) -> None:
        row = self.box_list.currentRow()
        if row >= 0:
            self.box_list.takeItem(row)

    def _placeholder(self, title: str) -> None:
        QMessageBox.information(self, title, "当前为界面骨架，实际功能将在后续接入。")

    # 插入点：零件标注数据模型（YOLO bbox、旋转矩形、类别映射、预标注交互）。


if __name__ == "__main__":
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from app.standalone import run_page

    raise SystemExit(run_page(sys.modules[__name__].PartAnnotationPage))
