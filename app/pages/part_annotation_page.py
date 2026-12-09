"""零件标注页：按 1~2 秒抽帧，用矩形框标出零件/工具，导出 YOLO 训练标签。

使用方法：
    1. 点击“打开视频”，系统按约 1.5 秒间隔自动抽取待标注帧；
    2. 用“上一帧 / 下一帧”切换帧，在画面上按住左键拖拽框出零件/工具；
    3. 画框前先在“零件类别”里选好当前类别；
    4. 可删除选中的框，“半自动预标注”当前为模拟候选框（后续接入 YOLOv26）；
    5. 点“保存标注”导出：抽出的帧图像 + YOLO 格式 txt + classes.txt。

说明：
    - 框坐标按图像像素保存，导出时归一化为 YOLO 的 cx/cy/w/h；
    - 零件类别在项目内需全局统一，本页提供可编辑下拉框。
"""

from __future__ import annotations

from pathlib import Path

import cv2
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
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

    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from app.pages.base_page import BasePage
    from app.services.project_hub import project_hub
    from app.widgets.frame_canvas import FrameCanvas
    from app.widgets.frame_utils import frame_to_pixmap
    from core.video import VideoReader
else:
    from .base_page import BasePage
    from ..services.project_hub import project_hub
    from ..widgets.frame_canvas import FrameCanvas
    from ..widgets.frame_utils import frame_to_pixmap
    from core.video import VideoReader


class PartAnnotationPage(BasePage):
    """零件标注页。"""

    # 自动抽帧间隔（秒），文档建议 1~2 秒，取中间值 1.5。
    SAMPLE_INTERVAL = 1.5

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(
            "零件标注",
            "逐帧框选零件与工具，生成 YOLO 训练标注。",
            parent,
        )
        self.reader: VideoReader | None = None
        self.video_path: Path | None = None
        self.sampled_indices: list[int] = []
        self.current_pos = 0
        # frame_index -> [{label, x1, y1, x2, y2}, ...]
        self.annotations: dict[int, list[dict]] = {}
        # 当前项目（来自 project_hub，随项目管理页切换而更新）
        self.current_project = project_hub.project
        project_hub.project_changed.connect(self._on_project_changed)

        self._build_ui()
        self._populate_part_combo()
        self.set_result("检测结果：未加载视频")
        self.set_tip("操作提示：加载视频后拖拽画框，选择类别后保存。")

    # ------------------------------------------------------------------
    # UI 构建
    # ------------------------------------------------------------------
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
        self.part_combo.setEditable(True)
        pre_button = QPushButton("半自动预标注")
        save_button = QPushButton("保存标注")
        control_layout.addWidget(open_button)
        control_layout.addWidget(prev_button)
        control_layout.addWidget(next_button)
        control_layout.addWidget(self.frame_label)
        control_layout.addWidget(self.auto_check)
        control_layout.addWidget(QLabel("零件类别"))
        control_layout.addWidget(self.part_combo)
        control_layout.addWidget(pre_button)
        control_layout.addWidget(save_button)
        self.add_to_content(control_box)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        self.canvas = FrameCanvas()
        splitter.addWidget(self.canvas)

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

        open_button.clicked.connect(self._open_video)
        prev_button.clicked.connect(lambda: self._move_frame(-1))
        next_button.clicked.connect(lambda: self._move_frame(1))
        self.canvas.box_drawn.connect(self._on_box_drawn)
        pre_button.clicked.connect(self._pre_annotate)
        save_button.clicked.connect(self._save_labels)
        delete_button.clicked.connect(self._delete_selected)

    # ------------------------------------------------------------------
    # 视频打开 / 抽帧 / 导航
    # ------------------------------------------------------------------
    def _open_video(self) -> None:
        """打开视频并计算待标注的抽帧列表。"""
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
        self.annotations = {}
        self._build_sample_indices()
        self.current_pos = 0
        self.set_result(f"检测结果：已抽出 {len(self.sampled_indices)} 帧")
        if self.sampled_indices:
            self._show_frame(0)
        self.set_tip("操作提示：拖拽画框，画框前先选好零件类别。")

    def _build_sample_indices(self) -> None:
        """按固定间隔抽取帧号，避免对长视频一次性抽太多。"""
        if self.reader is None:
            self.sampled_indices = []
            return
        interval = max(1, int(round(self.reader.fps * self.SAMPLE_INTERVAL)))
        self.sampled_indices = list(range(0, self.reader.frame_count, interval))

    def _move_frame(self, delta: int) -> None:
        """在抽帧列表内前后切换。"""
        if not self.sampled_indices:
            QMessageBox.information(self, "提示", "请先打开视频。")
            return
        new_pos = self.current_pos + delta
        if 0 <= new_pos < len(self.sampled_indices):
            self._show_frame(new_pos)

    def _show_frame(self, pos: int) -> None:
        """显示抽帧列表中的第 pos 帧，并同步该帧已有标注。"""
        if self.reader is None or not (0 <= pos < len(self.sampled_indices)):
            return
        self.current_pos = pos
        frame_index = self.sampled_indices[pos]
        frame = self.reader.read_frame(frame_index)
        if frame is None:
            return
        self.canvas.set_pixmap(frame_to_pixmap(frame))
        self.canvas.set_boxes(self.annotations.get(frame_index, []))
        self.frame_label.setText(
            f"当前帧：{frame_index}（{pos + 1}/{len(self.sampled_indices)}）"
        )
        self._refresh_box_list()

    # ------------------------------------------------------------------
    # 标注框：添加 / 删除 / 预标注
    # ------------------------------------------------------------------
    def _on_box_drawn(self, x1: int, y1: int, x2: int, y2: int) -> None:
        """画布拖拽完成一个框后回调，登记到当前帧。"""
        if not self.sampled_indices:
            return
        if x2 <= x1 or y2 <= y1:
            return
        label = self.part_combo.currentText().strip() or "未分类"
        frame_index = self.sampled_indices[self.current_pos]
        self.annotations.setdefault(frame_index, []).append(
            {"label": label, "x1": x1, "y1": y1, "x2": x2, "y2": y2}
        )
        if self.part_combo.findText(label) < 0:
            self.part_combo.addItem(label)
        self.canvas.set_boxes(self.annotations[frame_index])
        self._refresh_box_list()

    def _delete_selected(self) -> None:
        """删除当前帧选中的标注框。"""
        row = self.box_list.currentRow()
        if row < 0:
            QMessageBox.information(self, "提示", "请先选择要删除的框。")
            return
        if not self.sampled_indices:
            return
        frame_index = self.sampled_indices[self.current_pos]
        boxes = self.annotations.get(frame_index, [])
        if 0 <= row < len(boxes):
            boxes.pop(row)
        self.canvas.set_boxes(boxes)
        self._refresh_box_list()

    def _pre_annotate(self) -> None:
        """半自动预标注：当前为模拟，生成一个居中候选框。

        插入点：接入 YOLOv26 后，用模型输出替换这里的手工候选框。
        """
        if self.reader is None or not self.sampled_indices:
            QMessageBox.information(self, "提示", "请先打开视频。")
            return
        w, h = self.reader.width, self.reader.height
        frame_index = self.sampled_indices[self.current_pos]
        self.annotations.setdefault(frame_index, []).append(
            {"label": self.part_combo.currentText().strip() or "候选",
             "x1": int(w * 0.2), "y1": int(h * 0.2), "x2": int(w * 0.8), "y2": int(h * 0.8)}
        )
        self.canvas.set_boxes(self.annotations[frame_index])
        self._refresh_box_list()
        self.set_tip("操作提示：当前为模拟预标注，接入 YOLOv26 后替换为真实候选框。")

    # ------------------------------------------------------------------
    # 列表刷新 / 导出 YOLO 标签
    # ------------------------------------------------------------------
    def _refresh_box_list(self) -> None:
        """刷新右侧当前帧标注框列表。"""
        self.box_list.clear()
        if not self.sampled_indices:
            return
        frame_index = self.sampled_indices[self.current_pos]
        for box in self.annotations.get(frame_index, []):
            self.box_list.addItem(
                f"{box['label']}：(x1={box['x1']}, y1={box['y1']}, x2={box['x2']}, y2={box['y2']})"
            )

    def _save_labels(self) -> None:
        """导出标注：帧图像 + YOLO txt + classes.txt 到用户选择的目录。"""
        if self.reader is None or self.video_path is None:
            QMessageBox.information(self, "提示", "请先打开视频。")
            return
        if not self.annotations:
            QMessageBox.information(self, "提示", "当前没有任何标注框。")
            return
        default_dir = (self.current_project.root_dir
                       if self.current_project and self.current_project.root_dir
                       else str(Path(__file__).resolve().parents[2]))
        out_dir = QFileDialog.getExistingDirectory(self, "选择导出目录", default_dir)
        if not out_dir:
            return
        out_dir = Path(out_dir) / f"{self.video_path.stem}_parts"
        out_dir.mkdir(parents=True, exist_ok=True)

        # 类别表：以零件下拉框当前全部项为准，编号即 class_id。
        classes = [self.part_combo.itemText(i).strip()
                   for i in range(self.part_combo.count())]
        classes = [c for c in classes if c]

        w, h = self.reader.width, self.reader.height
        written = 0
        for frame_index, boxes in self.annotations.items():
            frame = self.reader.read_frame(frame_index)
            if frame is None:
                continue
            cv2.imwrite(str(out_dir / f"{frame_index:06d}.jpg"), frame)
            lines = []
            for box in boxes:
                label = box["label"]
                if label not in classes:
                    classes.append(label)
                class_id = classes.index(label)
                cx = ((box["x1"] + box["x2"]) / 2) / max(w, 1)
                cy = ((box["y1"] + box["y2"]) / 2) / max(h, 1)
                bw = abs(box["x2"] - box["x1"]) / max(w, 1)
                bh = abs(box["y2"] - box["y1"]) / max(h, 1)
                lines.append(f"{class_id} {cx:.6f} {cy:.6f} {bw:.6f} {bh:.6f}")
            (out_dir / f"{frame_index:06d}.txt").write_text("\n".join(lines), encoding="utf-8")
            written += 1

        (out_dir / "classes.txt").write_text("\n".join(classes), encoding="utf-8")
        self.set_result(f"检测结果：已导出 {written} 帧标注")
        self.set_tip(f"操作提示：YOLO 标注已导出到 {out_dir}")

    # ------------------------------------------------------------------
    # 与项目管理页联动
    # ------------------------------------------------------------------
    def _on_project_changed(self, project) -> None:
        """项目管理页切换/保存项目后，刷新本页的零件类别下拉。"""
        self.current_project = project
        self._populate_part_combo()

    def _populate_part_combo(self) -> None:
        """用当前项目的零件类别表填充下拉；无项目时用默认项。"""
        self.part_combo.blockSignals(True)
        self.part_combo.clear()
        names = self.current_project.part_classes if self.current_project else []
        self.part_combo.addItems(names or ["阀体", "O型圈", "螺丝", "扳手"])
        self.part_combo.blockSignals(False)


if __name__ == "__main__":
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from app.standalone import run_page

    raise SystemExit(run_page(sys.modules[__name__].PartAnnotationPage))
