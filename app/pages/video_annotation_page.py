"""视频标注页：播放视频，按时间段标记步骤起止，保存为 JSON 标注。

使用方法：
    1. 点击“打开视频”加载本地视频，时间轴与画面同步；
    2. 用“播放/暂停”或拖动时间轴定位到步骤开始点，点“标记起点”；
    3. 定位到结束点，点“标记终点”，选择步骤名后点“确认”；
    4. 可重复标注多个片段，右侧列表显示已标注片段；
    5. 点“保存 JSON”把标注写入 data/annotations/<视频名>.json；
    6. 再次打开同一视频时，会自动加载已有的标注 JSON。

说明：
    - 步骤名在项目内需全局统一（对应 class_map），本页提供可编辑下拉框；
    - 未标注的时间段不参与训练（展开为逐帧标签时记为 -1）。
"""

from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import QTimer, Qt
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

    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from app.pages.base_page import BasePage
    from app.services.project_hub import project_hub
    from app.widgets.frame_utils import frame_to_pixmap
    from core.annotation import build_class_map
    from core.schemas import Step, VideoAnnotation
    from core.video import VideoReader
else:
    from .base_page import BasePage
    from ..services.project_hub import project_hub
    from ..widgets.frame_utils import frame_to_pixmap
    from core.annotation import build_class_map
    from core.schemas import Step, VideoAnnotation
    from core.video import VideoReader


class VideoAnnotationPage(BasePage):
    """视频标注页。"""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(
            "视频标注",
            "播放视频并标记每个步骤的起止时间。",
            parent,
        )
        self.reader: VideoReader | None = None
        self.video_path: Path | None = None
        self.frame_index = 0
        self.start_seconds: float | None = None
        self.end_seconds: float | None = None
        # 已确认片段：[(步骤名, 起点秒, 终点秒), ...]
        self.segments: list[tuple[str, float, float]] = []
        # 当前项目（来自 project_hub，随项目管理页切换而更新）
        self.current_project = project_hub.project
        project_hub.project_changed.connect(self._on_project_changed)

        self._play_timer = QTimer(self)
        self._play_timer.timeout.connect(self._on_play_tick)

        self._build_ui()
        self._populate_step_combo()
        self.set_result("检测结果：未加载视频")
        self.set_tip("操作提示：加载视频后，播放到步骤开始点标记起点，结束点标记终点。")

    # ------------------------------------------------------------------
    # UI 构建
    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        control_box = QGroupBox("视频控制")
        control_layout = QHBoxLayout(control_box)
        open_button = QPushButton("打开视频")
        self.play_button = QPushButton("播放")
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(0, 0)
        self.time_label = QLabel("00.00 / 00.00 秒")
        control_layout.addWidget(open_button)
        control_layout.addWidget(self.play_button)
        control_layout.addWidget(self.slider, 1)
        control_layout.addWidget(self.time_label)
        self.add_to_content(control_box)

        splitter = QSplitter(Qt.Orientation.Horizontal)

        self.video_label = QLabel("视频画面")
        self.video_label.setObjectName("imageView")
        self.video_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.video_label.setMinimumSize(480, 320)
        splitter.addWidget(self.video_label)

        annotate_box = QGroupBox("步骤标注")
        annotate_layout = QVBoxLayout(annotate_box)
        annotate_layout.addWidget(QLabel("步骤名"))
        self.step_combo = QComboBox()
        self.step_combo.setEditable(True)
        annotate_layout.addWidget(self.step_combo)

        mark_layout = QHBoxLayout()
        start_button = QPushButton("标记起点")
        end_button = QPushButton("标记终点")
        confirm_button = QPushButton("确认")
        whole_button = QPushButton("整段设为该步骤")
        mark_layout.addWidget(start_button)
        mark_layout.addWidget(end_button)
        mark_layout.addWidget(confirm_button)
        annotate_layout.addWidget(whole_button)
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

        open_button.clicked.connect(self._open_video)
        self.play_button.clicked.connect(self._toggle_play)
        self.slider.valueChanged.connect(self._on_slider_moved)
        start_button.clicked.connect(lambda: self._mark("start"))
        end_button.clicked.connect(lambda: self._mark("end"))
        confirm_button.clicked.connect(self._confirm_segment)
        whole_button.clicked.connect(self._set_whole_video_to_step)
        delete_button.clicked.connect(self._delete_selected)
        save_button.clicked.connect(self._save_json)

    # ------------------------------------------------------------------
    # 视频打开 / 播放
    # ------------------------------------------------------------------
    def _open_video(self) -> None:
        """打开视频并尝试加载同名标注 JSON。"""
        path, _ = QFileDialog.getOpenFileName(
            self, "选择视频", "", "视频文件 (*.mp4 *.avi *.mov *.mkv)"
        )
        if not path:
            return
        try:
            self.reader = VideoReader(path)
        except FileNotFoundError as exc:
            QMessageBox.warning(self, "打开失败", str(exc))
            return

        self.video_path = Path(path)
        self.frame_index = 0
        self.segments = []
        self.start_seconds = None
        self.end_seconds = None
        self.slider.setRange(0, max(0, self.reader.frame_count - 1))
        self.step_list.clear()
        self.start_label.setText("起点：--")
        self.end_label.setText("终点：--")
        self._show_frame(0)
        self._apply_project_default_step()
        self._load_existing_annotation()
        self.set_result(f"检测结果：已加载 {self.reader.frame_count} 帧")
        self.set_tip("操作提示：播放并标记步骤起止时间。")

    def _toggle_play(self) -> None:
        """播放 / 暂停切换。"""
        if self.reader is None:
            QMessageBox.information(self, "提示", "请先打开视频。")
            return
        if self._play_timer.isActive():
            self._play_timer.stop()
            self.play_button.setText("播放")
            return
        if self.frame_index >= self.reader.frame_count - 1:
            self.frame_index = 0
        interval = max(1, int(1000 / max(self.reader.fps, 1.0)))
        self._play_timer.start(interval)
        self.play_button.setText("暂停")

    def _on_play_tick(self) -> None:
        """播放定时器回调：顺序读下一帧。"""
        if self.reader is None:
            self._play_timer.stop()
            self.play_button.setText("播放")
            return
        self.frame_index += 1
        if self.frame_index >= self.reader.frame_count:
            self._play_timer.stop()
            self.play_button.setText("播放")
            self.frame_index = self.reader.frame_count - 1
        self._show_frame(self.frame_index)

    def _on_slider_moved(self, value: int) -> None:
        """时间轴拖动：跳转到对应帧（播放中先不响应，避免争抢）。"""
        if self.reader is None or self._play_timer.isActive():
            return
        self._show_frame(value)

    def _show_frame(self, index: int) -> None:
        """读取并显示指定帧。"""
        if self.reader is None:
            return
        frame = self.reader.read_frame(index)
        if frame is None:
            return
        self.frame_index = index
        self.slider.blockSignals(True)
        self.slider.setValue(index)
        self.slider.blockSignals(False)
        pixmap = frame_to_pixmap(frame)
        self.video_label.setPixmap(
            pixmap.scaled(self.video_label.size(), Qt.AspectRatioMode.KeepAspectRatio,
                          Qt.TransformationMode.SmoothTransformation)
        )
        current = index / max(self.reader.fps, 1.0)
        total = self.reader.frame_count / max(self.reader.fps, 1.0)
        self.time_label.setText(f"{current:06.2f} / {total:06.2f} 秒")

    # ------------------------------------------------------------------
    # 标注：起点 / 终点 / 确认 / 保存
    # ------------------------------------------------------------------
    def _mark(self, kind: str) -> None:
        """记录当前时间作为起点或终点。"""
        if self.reader is None:
            QMessageBox.information(self, "提示", "请先打开视频。")
            return
        seconds = self.frame_index / max(self.reader.fps, 1.0)
        if kind == "start":
            self.start_seconds = seconds
            self.start_label.setText(f"起点：{seconds:.2f} 秒")
        else:
            self.end_seconds = seconds
            self.end_label.setText(f"终点：{seconds:.2f} 秒")

    def _confirm_segment(self) -> None:
        """确认一个标注片段，加入列表。"""
        if self.start_seconds is None or self.end_seconds is None:
            QMessageBox.information(self, "提示", "请先标记起点和终点。")
            return
        if self.end_seconds <= self.start_seconds:
            QMessageBox.information(self, "提示", "终点必须晚于起点。")
            return
        name = self.step_combo.currentText().strip()
        if not name:
            QMessageBox.information(self, "提示", "请输入或选择步骤名。")
            return
        self.segments.append((name, self.start_seconds, self.end_seconds))
        if self.step_combo.findText(name) < 0:
            self.step_combo.addItem(name)
        self.step_list.addItem(f"{name}：{self.start_seconds:.2f} ~ {self.end_seconds:.2f} 秒")
        self.start_seconds = None
        self.end_seconds = None
        self.start_label.setText("起点：--")
        self.end_label.setText("终点：--")

    def _delete_selected(self) -> None:
        """删除选中的标注片段。"""
        row = self.step_list.currentRow()
        if row < 0:
            QMessageBox.information(self, "提示", "请先选择要删除的片段。")
            return
        self.step_list.takeItem(row)
        if 0 <= row < len(self.segments):
            self.segments.pop(row)

    def _save_json(self) -> None:
        """把当前标注保存为 JSON。"""
        if self.reader is None or self.video_path is None:
            QMessageBox.information(self, "提示", "请先打开视频。")
            return
        if not self.segments:
            QMessageBox.information(self, "提示", "请先标注至少一个片段。")
            return
        names = [s[0] for s in self.segments]
        class_map = build_class_map(names)
        steps = [Step(id=class_map[name], name=name, start=start, end=end)
                 for name, start, end in self.segments]
        annotation = VideoAnnotation(
            video=str(self.video_path),
            fps=self.reader.fps,
            frame_count=self.reader.frame_count,
            resolution=(self.reader.width, self.reader.height),
            steps=steps,
            class_map=class_map,
        )
        out_path = annotation.to_json(self._annotations_dir() / f"{self.video_path.stem}.json")
        self.set_result(f"检测结果：已保存 {len(steps)} 个片段")
        self.set_tip(f"操作提示：标注已保存到 {out_path}")

    def _load_existing_annotation(self) -> None:
        """打开视频后，若存在同名标注 JSON 则自动加载恢复。"""
        if self.video_path is None:
            return
        json_path = self._annotations_dir() / f"{self.video_path.stem}.json"
        if not json_path.exists():
            return
        try:
            ann = VideoAnnotation.from_json(json_path)
        except Exception as exc:  # 标注文件损坏时忽略，不阻断使用
            self.set_tip(f"操作提示：标注文件读取失败（{exc}）。")
            return
        self.segments = [(s.name, s.start, s.end) for s in ann.steps]
        self.step_list.clear()
        for name, start, end in self.segments:
            self.step_list.addItem(f"{name}：{start:.2f} ~ {end:.2f} 秒")
            if self.step_combo.findText(name) < 0:
                self.step_combo.addItem(name)
        self.set_tip("操作提示：已自动加载该视频的已有标注。")

    # ------------------------------------------------------------------
    # 与项目管理页联动
    # ------------------------------------------------------------------
    def _on_project_changed(self, project) -> None:
        """项目管理页切换/保存项目后，刷新本页的步骤下拉。"""
        self.current_project = project
        self._populate_step_combo()
        if project is not None:
            self.set_tip(f"操作提示：已切换到项目（{project.name}）")

    def _populate_step_combo(self) -> None:
        """用当前项目的步骤类别表填充步骤下拉；无项目时用默认项。"""
        self.step_combo.blockSignals(True)
        self.step_combo.clear()
        names = self.current_project.step_classes if self.current_project else []
        self.step_combo.addItems(names or ["取阀体", "放O型圈", "拧紧螺丝"])
        self.step_combo.blockSignals(False)

    def _apply_project_default_step(self) -> None:
        """打开视频后，若项目里该视频已指定步骤类别，则自动预选。"""
        if self.current_project is None or self.video_path is None:
            return
        for video in self.current_project.videos:
            if Path(video.path).name == self.video_path.name and video.step:
                index = self.step_combo.findText(video.step)
                if index < 0:
                    self.step_combo.addItem(video.step)
                    index = self.step_combo.count() - 1
                self.step_combo.setCurrentIndex(index)
                return

    def _annotations_dir(self) -> Path:
        """标注 JSON 的保存目录：优先当前项目，否则应用根目录。"""
        if self.current_project and self.current_project.root_dir:
            return Path(self.current_project.root_dir) / "data" / "annotations"
        return Path(__file__).resolve().parents[2] / "data" / "annotations"

    def _set_whole_video_to_step(self) -> None:
        """把整段视频一次性设为当前下拉选中的步骤。"""
        if self.reader is None:
            QMessageBox.information(self, "提示", "请先打开视频。")
            return
        self.start_seconds = 0.0
        self.end_seconds = self.reader.duration
        self.start_label.setText("起点：0.00 秒")
        self.end_label.setText(f"终点：{self.reader.duration:.2f} 秒")
        self._confirm_segment()


if __name__ == "__main__":
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from app.standalone import run_page

    raise SystemExit(run_page(sys.modules[__name__].VideoAnnotationPage))
