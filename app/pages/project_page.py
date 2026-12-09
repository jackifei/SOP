"""项目管理页：创建/切换项目，维护步骤/零件类别表，管理视频列表与导入分类。

使用方法：
    1. 点击“浏览”选定目录后，会自动扫描该目录下的项目（含一级子目录）并加入
       顶部“项目”下拉框，选择即可切换；
    2. 顶部的“项目”下拉框同时列出所有登记过的项目；
    3. 填写名称/版本、浏览保存目录后点“新建项目”，会在保存目录下创建 <名称>/ 文件夹；
    4. 在“步骤类别表 / 零件类别表”里增删类别，内容会自动写入 project.json；
    5. “导入视频”前先在“导入步骤”里选好所属步骤（可选“未分类”），视频会复制到
       项目 data/videos/ 目录并带步骤分类记录；
    6. 当前项目会通过 project_hub 广播给视频标注页、零件标注页，切换项目后它们同步刷新。

说明：
    - 项目文件夹路径在“新建项目”后固定；
    - 删除视频列表项默认不删除磁盘文件。
"""

from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QFileDialog,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSplitter,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

if __package__ in (None, ""):
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from app.pages.base_page import BasePage
    from app.services.project_hub import project_hub
    from app.services.project_service import ProjectService
    from core.schemas import ProjectInfo
else:
    from .base_page import BasePage
    from ..services.project_hub import project_hub
    from ..services.project_service import ProjectService
    from core.schemas import ProjectInfo


class ProjectPage(BasePage):
    """项目管理页。"""

    # 视频“未分类”的显示占位。
    UNCLASSIFIED = "未分类"

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(
            "项目管理",
            "创建项目、维护类别表、导入并分类视频。",
            parent,
        )
        self.service = ProjectService()
        self.current_project: ProjectInfo | None = None
        self._loading = False
        self._projects_cache: list[ProjectInfo] = []
        self._build_ui()
        self._refresh_project_combo(select_root=None)
        self.set_result("检测结果：尚未打开项目")
        self.set_tip("操作提示：从顶部项目下拉选择或新建项目。")

    # ------------------------------------------------------------------
    # UI 构建
    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        project_box = QGroupBox("项目信息")
        project_layout = QHBoxLayout(project_box)

        project_layout.addWidget(QLabel("项目"))
        self.project_combo = QComboBox()
        self.project_combo.setMinimumWidth(170)
        project_layout.addWidget(self.project_combo)

        project_layout.addWidget(QLabel("名称"))
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("产品名_版本")
        project_layout.addWidget(self.name_edit, 1)
        project_layout.addWidget(QLabel("版本"))
        self.version_edit = QLineEdit()
        self.version_edit.setPlaceholderText("1.0.0")
        self.version_edit.setMaximumWidth(90)
        project_layout.addWidget(self.version_edit)
        project_layout.addWidget(QLabel("目录"))
        self.dir_edit = QLineEdit()
        self.dir_edit.setPlaceholderText("保存目录（新建项目用）")
        project_layout.addWidget(self.dir_edit, 2)

        browse_button = QPushButton("浏览")
        new_button = QPushButton("新建项目")
        open_button = QPushButton("打开项目")
        save_button = QPushButton("保存项目")
        project_layout.addWidget(browse_button)
        project_layout.addWidget(new_button)
        project_layout.addWidget(open_button)
        project_layout.addWidget(save_button)
        self.add_to_content(project_box)

        splitter = QSplitter(Qt.Orientation.Horizontal)

        video_box = QGroupBox("视频列表")
        video_layout = QVBoxLayout(video_box)
        self.video_tree = QTreeWidget()
        self.video_tree.setHeaderLabels(["步骤 / 视频"])
        self.video_tree.setAlternatingRowColors(True)
        video_layout.addWidget(self.video_tree, 1)

        import_row = QHBoxLayout()
        import_row.addWidget(QLabel("导入步骤"))
        self.import_step_combo = QComboBox()
        self.import_step_combo.setMinimumWidth(140)
        import_row.addWidget(self.import_step_combo)
        import_button = QPushButton("导入视频")
        remove_video_button = QPushButton("删除视频")
        import_row.addWidget(import_button)
        import_row.addWidget(remove_video_button)
        import_row.addStretch(1)
        video_layout.addLayout(import_row)
        splitter.addWidget(video_box)

        tabs = QTabWidget()
        self.step_table = self._make_category_table(["步骤名"])
        self.part_table = self._make_category_table(["零件名"])
        tabs.addTab(self.step_table["group"], "步骤类别表")
        tabs.addTab(self.part_table["group"], "零件类别表")
        splitter.addWidget(tabs)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([480, 480])
        self.add_to_content(splitter, stretch=1)

        self.project_combo.currentIndexChanged.connect(self._on_project_combo_changed)
        browse_button.clicked.connect(self._browse_dir)
        new_button.clicked.connect(self._new_project)
        open_button.clicked.connect(self._open_project)
        save_button.clicked.connect(self._save_project)
        import_button.clicked.connect(self._import_videos)
        remove_video_button.clicked.connect(self._remove_selected_video)
        self.step_table["add"].clicked.connect(lambda: self._add_row(self.step_table["table"]))
        self.step_table["remove"].clicked.connect(lambda: self._remove_row(self.step_table["table"]))
        self.part_table["add"].clicked.connect(lambda: self._add_row(self.part_table["table"]))
        self.part_table["remove"].clicked.connect(lambda: self._remove_row(self.part_table["table"]))
        self.step_table["table"].itemChanged.connect(self._on_table_changed)
        self.part_table["table"].itemChanged.connect(self._on_table_changed)

    def _make_category_table(self, headers: list[str]) -> dict:
        """构建一个“类别表”分组：表格 + 添加/删除按钮。"""
        group = QGroupBox("类别表")
        layout = QVBoxLayout(group)
        table = QTableWidget(0, len(headers))
        table.setHorizontalHeaderLabels(headers)
        table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        table.verticalHeader().setVisible(False)
        table.setAlternatingRowColors(True)
        table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        table.setEditTriggers(QAbstractItemView.EditTrigger.DoubleClicked)
        add_button = QPushButton("添加")
        remove_button = QPushButton("删除")
        actions = QHBoxLayout()
        actions.addWidget(add_button)
        actions.addWidget(remove_button)
        actions.addStretch(1)
        layout.addWidget(table, 1)
        layout.addLayout(actions)
        return {"group": group, "table": table, "add": add_button, "remove": remove_button}

    # ------------------------------------------------------------------
    # 项目选择下拉
    # ------------------------------------------------------------------
    def _refresh_project_combo(self, select_root: str | None) -> None:
        """刷新项目下拉：列出所有已登记项目，并选中指定项目。"""
        self._loading = True
        self._projects_cache = self.service.list_known_projects()
        self.project_combo.blockSignals(True)
        self.project_combo.clear()
        for project in self._projects_cache:
            self.project_combo.addItem(f"{project.name}（{project.version or '-'}）", project.root_dir)
        if select_root is not None:
            index = self.project_combo.findData(select_root)
            if index >= 0:
                self.project_combo.setCurrentIndex(index)
        self.project_combo.blockSignals(False)
        self._loading = False

    def _on_project_combo_changed(self, index: int) -> None:
        """下拉切换项目时载入对应项目。"""
        if self._loading or index < 0 or index >= len(self._projects_cache):
            return
        project = self._projects_cache[index]
        if self.current_project is not None and Path(project.root_dir) == Path(self.current_project.root_dir):
            return
        self._load_project(project)
        self.set_result(f"检测结果：已切换到项目（{project.name}）")
        self.set_tip(f"操作提示：项目目录 {project.root_dir}")

    # ------------------------------------------------------------------
    # 项目业务：新建 / 打开 / 保存
    # ------------------------------------------------------------------
    def _browse_dir(self) -> None:
        """选择目录：作为新建项目的保存目录，并自动扫描该目录下已有的项目。"""
        path = QFileDialog.getExistingDirectory(self, "选择目录")
        if path:
            self.dir_edit.setText(path)
            found = self.service.scan_projects(Path(path))
            if found:
                if len(found) == 1:
                    self._load_project(found[0])
                    self._refresh_project_combo(select_root=found[0].root_dir)
                    self.set_result(f"检测结果：已找到并打开项目（{found[0].name}）")
                    self.set_tip(f"操作提示：项目目录 {found[0].root_dir}")
                else:
                    self._refresh_project_combo(select_root=None)
                    self.set_result(f"检测结果：找到 {len(found)} 个项目，请从项目下拉选择")
                    self.set_tip("操作提示：已加入项目下拉，选择即可切换。")
            else:
                self._refresh_project_combo(select_root=None)
                self.set_result("检测结果：该目录下未找到项目")
                self.set_tip("操作提示：可填写名称与版本后点击新建项目。")

    def _new_project(self) -> None:
        """新建项目：校验输入 → 创建目录与 project.json → 载入并广播。"""
        name = self.name_edit.text().strip()
        version = self.version_edit.text().strip()
        base_dir = self.dir_edit.text().strip()
        if not base_dir:
            QMessageBox.warning(self, "提示", "请先选择保存目录。")
            return
        try:
            project = self.service.create_project(name, version, Path(base_dir))
        except ValueError as exc:
            QMessageBox.warning(self, "新建项目失败", str(exc))
            return
        self._load_project(project)
        self._refresh_project_combo(select_root=project.root_dir)
        self.set_result(f"检测结果：项目已创建（{project.name}）")
        self.set_tip(f"操作提示：项目目录 {project.root_dir}")

    def _open_project(self) -> None:
        """打开已有项目目录并载入。"""
        path = QFileDialog.getExistingDirectory(self, "选择项目目录")
        if not path:
            return
        try:
            project = self.service.open_project(Path(path))
        except (FileNotFoundError, ValueError, KeyError) as exc:
            QMessageBox.warning(self, "打开项目失败", str(exc))
            return
        self._load_project(project)
        self._refresh_project_combo(select_root=project.root_dir)
        self.set_result(f"检测结果：已打开项目（{project.name}）")
        self.set_tip(f"操作提示：项目目录 {project.root_dir}")

    def _save_project(self) -> None:
        """显式保存当前项目。"""
        if self.current_project is None:
            QMessageBox.warning(self, "提示", "尚未打开或创建项目。")
            return
        if not self.name_edit.text().strip():
            QMessageBox.warning(self, "提示", "项目名称不能为空。")
            return
        self._persist(notify=True)
        self._refresh_project_combo(select_root=self.current_project.root_dir)

    # ------------------------------------------------------------------
    # 视频业务：导入 / 删除
    # ------------------------------------------------------------------
    def _import_videos(self) -> None:
        """导入视频并按“导入步骤”分类。"""
        if self.current_project is None:
            QMessageBox.warning(self, "提示", "请先新建或选择项目。")
            return
        files, _ = QFileDialog.getOpenFileNames(
            self,
            "选择视频",
            "",
            "视频文件 (*.mp4 *.avi *.mov *.mkv);;所有文件 (*.*)",
        )
        if not files:
            return
        step = self.import_step_combo.currentText()
        if step == self.UNCLASSIFIED:
            step = ""
        imported = self.service.import_videos(self.current_project, [Path(f) for f in files], step=step)
        self._persist(notify=True)
        self._refresh_video_tree()
        self.set_result(f"检测结果：已导入 {len(imported)} 个视频")
        self.set_tip(f"操作提示：视频已复制到 {self.current_project.root_dir}\\data\\videos")

    def _remove_selected_video(self) -> None:
        """从项目配置中移除选中的视频（默认不删除磁盘文件）。"""
        if self.current_project is None:
            QMessageBox.warning(self, "提示", "请先新建或选择项目。")
            return
        item = self.video_tree.currentItem()
        if item is None or item.parent() is None:
            QMessageBox.information(self, "提示", "请先选择要删除的视频。")
            return
        rel = item.data(0, Qt.ItemDataRole.UserRole)
        if not rel:
            return
        self.service.remove_video(self.current_project, rel, delete_file=False)
        self._persist()
        self._refresh_video_tree()
        self.set_tip("操作提示：已从列表移除（磁盘文件保留）。")

    # ------------------------------------------------------------------
    # 界面 <-> 数据 同步
    # ------------------------------------------------------------------
    def _load_project(self, project: ProjectInfo) -> None:
        """把项目内容填充到界面，并广播给其他页面。"""
        self.current_project = project
        self._loading = True
        self.name_edit.setText(project.name)
        self.version_edit.setText(project.version)
        self.dir_edit.setText(project.root_dir)
        self._set_table_names(self.step_table["table"], project.step_classes)
        self._set_table_names(self.part_table["table"], project.part_classes)
        self._loading = False
        self._refresh_import_step_combo()
        self._refresh_video_tree()
        project_hub.set_project(project)

    def _collect_project(self) -> ProjectInfo:
        """从界面控件收集当前编辑结果。"""
        assert self.current_project is not None
        return ProjectInfo(
            name=self.name_edit.text().strip(),
            version=self.version_edit.text().strip(),
            root_dir=self.current_project.root_dir,
            step_classes=self._read_table_names(self.step_table["table"]),
            part_classes=self._read_table_names(self.part_table["table"]),
            videos=list(self.current_project.videos),
        )

    @staticmethod
    def _read_table_names(table: QTableWidget) -> list[str]:
        """读取表格第 0 列的非空名称，去重并保持顺序。"""
        names: list[str] = []
        for row in range(table.rowCount()):
            item = table.item(row, 0)
            text = item.text().strip() if item else ""
            if text and text not in names:
                names.append(text)
        return names

    @staticmethod
    def _set_table_names(table: QTableWidget, names: list[str]) -> None:
        """把名称列表填入表格。"""
        table.setRowCount(0)
        for name in names:
            row = table.rowCount()
            table.insertRow(row)
            item = QTableWidgetItem(name)
            item.setTextAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            table.setItem(row, 0, item)

    def _refresh_import_step_combo(self) -> None:
        """同步“导入步骤”下拉：未分类 + 当前步骤类别表。"""
        self.import_step_combo.blockSignals(True)
        self.import_step_combo.clear()
        self.import_step_combo.addItem(self.UNCLASSIFIED)
        steps = self._read_table_names(self.step_table["table"]) if self.current_project else []
        for name in steps:
            self.import_step_combo.addItem(name)
        self.import_step_combo.blockSignals(False)

    def _refresh_video_tree(self) -> None:
        """按 project.videos 重建视频列表树，显示步骤分类。"""
        self.video_tree.clear()
        if self.current_project is None:
            return
        root = QTreeWidgetItem([f"视频列表（{len(self.current_project.videos)}）"])
        for video in self.current_project.videos:
            label = f"[{video.step or self.UNCLASSIFIED}] {Path(video.path).name}"
            child = QTreeWidgetItem([label])
            child.setData(0, Qt.ItemDataRole.UserRole, video.path)
            child.setToolTip(0, video.path)
            root.addChild(child)
        self.video_tree.addTopLevelItem(root)
        root.setExpanded(True)

    def _on_table_changed(self, _item: QTableWidgetItem) -> None:
        """类别表被编辑后自动保存并同步导入步骤下拉。"""
        if not self._loading and self.current_project is not None:
            self._persist()
            self._refresh_import_step_combo()

    def _persist(self, notify: bool = False) -> Path | None:
        """把界面内容写回 project.json，并广播给其他页面。"""
        if self.current_project is None:
            return None
        project = self._collect_project()
        if not project.name:
            return None
        path = self.service.save_project(project)
        self.current_project = project
        project_hub.set_project(project)
        if notify:
            self.set_result(f"检测结果：已保存（{path}）")
            self.set_tip("操作提示：项目配置已保存。")
        return path

    # ------------------------------------------------------------------
    # 类别表通用操作
    # ------------------------------------------------------------------
    def _add_row(self, table: QTableWidget) -> None:
        """在类别表末尾追加一行。"""
        row = table.rowCount()
        table.insertRow(row)
        table.setItem(row, 0, QTableWidgetItem(""))

    def _remove_row(self, table: QTableWidget) -> None:
        """删除类别表当前选中行并自动保存。"""
        row = table.currentRow()
        if row < 0:
            QMessageBox.information(self, "提示", "请先选择要删除的行。")
            return
        table.removeRow(row)
        self._persist()
        self._refresh_import_step_combo()


if __name__ == "__main__":
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from app.standalone import run_page

    raise SystemExit(run_page(sys.modules[__name__].ProjectPage))
