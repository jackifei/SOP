"""项目管理页：新建/打开/保存项目，维护步骤/零件类别表，管理视频列表。

使用方法：
    1. 点击“浏览”选择项目保存目录，填写“名称”和“版本”；
    2. 点击“新建项目”，会在保存目录下创建 <名称>/ 文件夹并写入 project.json；
    3. 在“步骤类别表 / 零件类别表”里增删类别，在“视频列表”里导入视频；
    4. 点击“保存项目”把当前编辑结果写回 project.json；
    5. 下次点击“打开项目”选择项目目录即可恢复全部内容。

说明：
    - 项目文件夹路径在“新建项目”后固定，改名只影响配置里的 name 字段；
    - 导入的视频会复制到 <项目>/data/videos/ 下，删除列表项默认不删除磁盘文件。
"""

from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QAbstractItemView,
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
    from app.services.project_service import ProjectService
    from core.schemas import ProjectInfo
else:
    from .base_page import BasePage
    from ..services.project_service import ProjectService
    from core.schemas import ProjectInfo


class ProjectPage(BasePage):
    """项目管理页。"""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(
            "项目管理",
            "创建项目、维护步骤/零件类别表与视频列表。",
            parent,
        )
        self.service = ProjectService()
        self.current_project: ProjectInfo | None = None
        self._build_ui()
        self.set_result("检测结果：尚未打开项目")
        self.set_tip("操作提示：先浏览并新建项目，或打开已有项目。")

    # ------------------------------------------------------------------
    # UI 构建
    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        # 顶部：项目信息与操作
        project_box = QGroupBox("项目信息")
        project_layout = QHBoxLayout(project_box)
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("产品名_版本，如：阀体装配_v1")
        self.version_edit = QLineEdit()
        self.version_edit.setPlaceholderText("版本号，如：1.0.0")
        self.dir_edit = QLineEdit()
        self.dir_edit.setPlaceholderText("保存目录（新建项目用）")
        browse_button = QPushButton("浏览")
        new_button = QPushButton("新建项目")
        open_button = QPushButton("打开项目")
        save_button = QPushButton("保存项目")

        project_layout.addWidget(QLabel("名称"))
        project_layout.addWidget(self.name_edit, 1)
        project_layout.addWidget(QLabel("版本"))
        project_layout.addWidget(self.version_edit, 1)
        project_layout.addWidget(QLabel("目录"))
        project_layout.addWidget(self.dir_edit, 2)
        project_layout.addWidget(browse_button)
        project_layout.addWidget(new_button)
        project_layout.addWidget(open_button)
        project_layout.addWidget(save_button)
        self.add_to_content(project_box)

        # 中部：左侧视频列表，右侧两套类别表
        splitter = QSplitter(Qt.Orientation.Horizontal)

        video_box = QGroupBox("视频列表")
        video_layout = QVBoxLayout(video_box)
        self.video_tree = QTreeWidget()
        self.video_tree.setHeaderLabels(["步骤 / 视频"])
        self.video_tree.setAlternatingRowColors(True)
        import_button = QPushButton("导入视频")
        remove_video_button = QPushButton("删除视频")
        video_actions = QHBoxLayout()
        video_actions.addWidget(import_button)
        video_actions.addWidget(remove_video_button)
        video_actions.addStretch(1)
        video_layout.addWidget(self.video_tree, 1)
        video_layout.addLayout(video_actions)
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

        # 信号绑定：全部指向下方对应的业务方法。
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
    # 项目业务：新建 / 打开 / 保存
    # ------------------------------------------------------------------
    def _browse_dir(self) -> None:
        """选择新建项目的保存目录。"""
        path = QFileDialog.getExistingDirectory(self, "选择项目保存目录")
        if path:
            self.dir_edit.setText(path)

    def _new_project(self) -> None:
        """新建项目：校验输入 → 创建目录与 project.json → 载入界面。"""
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
        self.set_result(f"检测结果：项目已创建（{project.name}）")
        self.set_tip("操作提示：可继续维护类别表、导入视频，完成后点击保存项目。")

    def _open_project(self) -> None:
        """打开已有项目目录，载入 project.json。"""
        path = QFileDialog.getExistingDirectory(self, "选择项目目录")
        if not path:
            return
        try:
            project = self.service.open_project(Path(path))
        except (FileNotFoundError, ValueError, KeyError) as exc:
            QMessageBox.warning(self, "打开项目失败", str(exc))
            return
        self._load_project(project)
        self.set_result(f"检测结果：已打开项目（{project.name}）")
        self.set_tip("操作提示：修改后请点击保存项目。")

    def _save_project(self) -> None:
        """把界面当前编辑结果写回 project.json。"""
        if self.current_project is None:
            QMessageBox.warning(self, "提示", "尚未打开或创建项目。")
            return
        project = self._collect_project()
        if not project.name:
            QMessageBox.warning(self, "提示", "项目名称不能为空。")
            return
        path = self.service.save_project(project)
        self.current_project = project
        self.set_result(f"检测结果：已保存（{path}）")
        self.set_tip("操作提示：项目配置已保存。")

    # ------------------------------------------------------------------
    # 视频业务：导入 / 删除
    # ------------------------------------------------------------------
    def _import_videos(self) -> None:
        """导入视频：复制到项目 data/videos/ 并登记到项目配置。"""
        if self.current_project is None:
            QMessageBox.warning(self, "提示", "请先新建或打开项目。")
            return
        files, _ = QFileDialog.getOpenFileNames(
            self,
            "选择视频",
            "",
            "视频文件 (*.mp4 *.avi *.mov *.mkv);;所有文件 (*.*)",
        )
        if not files:
            return
        imported = self.service.import_videos(self.current_project, [Path(f) for f in files])
        self.service.save_project(self.current_project)
        self._refresh_video_tree()
        self.set_result(f"检测结果：已导入 {len(imported)} 个视频")
        self.set_tip("操作提示：视频已复制到项目 data/videos/ 目录。")

    def _remove_selected_video(self) -> None:
        """从项目配置中移除选中的视频（默认不删除磁盘文件）。"""
        if self.current_project is None:
            QMessageBox.warning(self, "提示", "请先新建或打开项目。")
            return
        item = self.video_tree.currentItem()
        if item is None or item.parent() is None:
            QMessageBox.information(self, "提示", "请先选择要删除的视频。")
            return
        rel = item.data(0, Qt.ItemDataRole.UserRole)
        if not rel:
            return
        self.service.remove_video(self.current_project, rel, delete_file=False)
        self.service.save_project(self.current_project)
        self._refresh_video_tree()
        self.set_tip("操作提示：已从列表移除（磁盘文件保留）。")

    # ------------------------------------------------------------------
    # 界面 <-> 数据 同步
    # ------------------------------------------------------------------
    def _load_project(self, project: ProjectInfo) -> None:
        """把 ProjectInfo 的内容填充到界面控件。"""
        self.current_project = project
        self.name_edit.setText(project.name)
        self.version_edit.setText(project.version)
        self.dir_edit.setText(project.root_dir)
        self._set_table_names(self.step_table["table"], project.step_classes)
        self._set_table_names(self.part_table["table"], project.part_classes)
        self._refresh_video_tree()

    def _collect_project(self) -> ProjectInfo:
        """从界面控件收集当前编辑结果，生成新的 ProjectInfo。

        注意：root_dir 与 videos 以 current_project 为准（视频只在导入/删除时变更）。
        """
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

    def _refresh_video_tree(self) -> None:
        """按 project.videos 重建视频列表树。"""
        self.video_tree.clear()
        if self.current_project is None:
            return
        root = QTreeWidgetItem([f"视频列表（{len(self.current_project.videos)}）"])
        for rel in self.current_project.videos:
            child = QTreeWidgetItem([Path(rel).name])
            # 把相对路径存到 UserRole，删除/解析时取回。
            child.setData(0, Qt.ItemDataRole.UserRole, rel)
            child.setToolTip(0, rel)
            root.addChild(child)
        self.video_tree.addTopLevelItem(root)
        root.setExpanded(True)

    # ------------------------------------------------------------------
    # 类别表通用操作
    # ------------------------------------------------------------------
    def _add_row(self, table: QTableWidget) -> None:
        """在类别表末尾追加一行。"""
        row = table.rowCount()
        table.insertRow(row)
        item = QTableWidgetItem("")
        table.setItem(row, 0, item)

    def _remove_row(self, table: QTableWidget) -> None:
        """删除类别表当前选中行。"""
        row = table.currentRow()
        if row < 0:
            QMessageBox.information(self, "提示", "请先选择要删除的行。")
            return
        table.removeRow(row)


if __name__ == "__main__":
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from app.standalone import run_page

    raise SystemExit(run_page(sys.modules[__name__].ProjectPage))
