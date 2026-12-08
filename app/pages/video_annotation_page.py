from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QMessageBox,
    QPushButton,
    QSlider,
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


class VideoAnnotationPage(BasePage):
    """视频标注页：播放视频，按时间段标记步骤起止，保存为 JSON 标注。"""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(
            "视频标注",
            "播放视频并标记每个步骤的起止时间。",
            parent,
        )
        self._build_ui()
        self.set_result("检测结果：未加载视频")
        self.set_tip("操作提示：加载视频后，播放到步骤开始点标记起点，结束点标记终点。")

    def _build_ui(self) -> None:
        # 顶部：视频控制区
        control_box = QGroupBox("视频控制")
        control_layout = QHBoxLayout(control_box)
        open_button = QPushButton("打开视频")
        self.play_button = QPushButton("播放")
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(0, 0)
        self.time_label = QLabel("00:00 / 00:00")
        control_layout.addWidget(open_button)
        control_layout.addWidget(self.play_button)
        control_layout.addWidget(self.slider, 1)
        control_layout.addWidget(self.time_label)
        self.add_to_content(control_box)

        # 中部：左侧视频画面，右侧步骤标注
        splitter = QSplitter(Qt.Orientation.Horizontal)

        self.video_label = QLabel("视频画面\n\n（插入点：接入 OpenCV 解码，逐帧显示）")
        self.video_label.setObjectName("imageView")
        self.video_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.video_label.setMinimumSize(480, 320)
        splitter.addWidget(self.video_label)

        annotate_box = QGroupBox("步骤标注")
        annotate_layout = QVBoxLayout(annotate_box)
        self.step_combo = QComboBox()
        self.step_combo.addItems(["取阀体", "放O型圈", "拧紧螺丝"])
        annotate_layout.addWidget(QLabel("步骤名"))
        annotate_layout.addWidget(self.step_combo)

        mark_layout = QHBoxLayout()
        start_button = QPushButton("标记起点")
        end_button = QPushButton("标记终点")
        confirm_button = QPushButton("确认")
        mark_layout.addWidget(start_button)
        mark_layout.addWidget(end_button)
        mark_layout.addWidget(confirm_button)
        annotate_layout.addLayout(mark_layout)

        self.start_label = QLabel("起点：--")
        self.end_label = QLabel("终点：--")
        annotate_layout.addWidget(self.start_label)
        annotate_layout.addWidget(self.end_label)

        annotate_layout.addWidget(QLabel("已标注片段"))
        self.step_list = QListWidget()
        annotate_layout.addWidget(self.step_list, 1)

        bottom = QHBoxLayout()
        delete_button = QPushButton("删除选中")
        save_button = QPushButton("保存 JSON")
        bottom.addWidget(delete_button)
        bottom.addWidget(save_button)
        bottom.addStretch(1)
        annotate_layout.addLayout(bottom)
        splitter.addWidget(annotate_box)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 2)
        self.add_to_content(splitter, stretch=1)

        # 插入点：视频解码、时间轴同步、起止点记录与 JSON 写入在此接入。
        open_button.clicked.connect(self._open_video)
        self.play_button.clicked.connect(self._toggle_play)
        start_button.clicked.connect(lambda: self._mark("起点"))
        end_button.clicked.connect(lambda: self._mark("终点"))
        confirm_button.clicked.connect(self._confirm_segment)
        delete_button.clicked.connect(self._delete_selected)
        save_button.clicked.connect(lambda: self._placeholder("保存 JSON"))

    def _open_video(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "选择视频", "", "视频文件 (*.mp4 *.avi *.mov *.mkv)")
        if path:
            self.set_result(f"检测结果：已加载 {path}")
            self.set_tip("操作提示：视频解码尚未接入，当前仅演示界面。")

    def _toggle_play(self) -> None:
        playing = self.play_button.text() == "播放"
        self.play_button.setText("暂停" if playing else "播放")

    def _mark(self, kind: str) -> None:
        if kind == "起点":
            self.start_label.setText("起点：00:00.00")
        else:
            self.end_label.setText("终点：00:00.00")

    def _confirm_segment(self) -> None:
        text = f"{self.step_combo.currentText()}：{self.start_label.text()} ~ {self.end_label.text()}"
        self.step_list.addItem(text)

    def _delete_selected(self) -> None:
        row = self.step_list.currentRow()
        if row >= 0:
            self.step_list.takeItem(row)

    def _placeholder(self, title: str) -> None:
        QMessageBox.information(self, title, "当前为界面骨架，实际功能将在后续接入。")

    # 插入点：标注数据模型（steps[{id,name,start,end}]、class_map、JSON 保存/加载）。


if __name__ == "__main__":
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from app.standalone import run_page

    raise SystemExit(run_page(sys.modules[__name__].VideoAnnotationPage))
