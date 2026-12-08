from __future__ import annotations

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
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from app.pages.base_page import BasePage
else:
    from .base_page import BasePage


class ProjectPage(BasePage):
    """项目管理页：新建/打开项目，维护步骤类别表与零件类别表，管理视频列表。"""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(
            "项目管理",
            "创建项目、维护步骤/零件类别表与视频列表。",
            parent,
        )
        self._build_ui()
        self._populate_demo()
        self.set_result("检测结果：尚未创建项目")
        self.set_tip("操作提示：先新建项目并录入类别表，再进入视频标注页。")

    def _build_ui(self) -> None:
        # 顶部：项目信息与操作
        project_box = QGroupBox("项目信息")
        project_layout = QHBoxLayout(project_box)
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("产品名_版本，如：阀体装配_v1")
        self.version_edit = QLineEdit()
        self.version_edit.setPlaceholderText("版本号")
        self.dir_edit = QLineEdit()
        self.dir_edit.setPlaceholderText("保存目录")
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

        # 中部：左侧视频列表，右侧类别表
        splitter = QSplitter(Qt.Orientation.Horizontal)

        video_box = QGroupBox("视频列表")
        video_layout = QVBoxLayout(video_box)
        self.video_tree = QTreeWidget()
        self.video_tree.setHeaderLabels(["步骤 / 视频"])
        self.video_tree.setAlternatingRowColors(True)
        import_button = QPushButton("导入视频")
        remove_video_button = QPushButton("删除视频")
        video_layout.addWidget(self.video_tree, 1)
        video_actions = QHBoxLayout()
        video_actions.addWidget(import_button)
        video_actions.addWidget(remove_video_button)
        video_actions.addStretch(1)
        video_layout.addLayout(video_actions)
        splitter.addWidget(video_box)

        tabs = QTabWidget()
        self.step_table = self._make_category_table(["步骤名"], ["取阀体", "放O型圈", "拧紧螺丝"])
        self.part_table = self._make_category_table(["零件名"], ["阀体", "O型圈", "螺丝", "扳手"])
        tabs.addTab(self.step_table["group"], "步骤类别表")
        tabs.addTab(self.part_table["group"], "零件类别表")
        splitter.addWidget(tabs)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([480, 480])
        self.add_to_content(splitter, stretch=1)

        # 插入点：项目配置读写（configs/default.yaml 或项目目录 project.json）在此接入。
        browse_button.clicked.connect(self._browse_dir)
        new_button.clicked.connect(lambda: self._placeholder("新建项目"))
        open_button.clicked.connect(lambda: self._placeholder("打开项目"))
        save_button.clicked.connect(lambda: self._placeholder("保存项目"))
        import_button.clicked.connect(lambda: self._placeholder("导入视频"))
        remove_video_button.clicked.connect(self._remove_selected_video)
        self.step_table["add"].clicked.connect(lambda: self._add_row(self.step_table["table"]))
        self.step_table["remove"].clicked.connect(lambda: self._remove_row(self.step_table["table"]))
        self.part_table["add"].clicked.connect(lambda: self._add_row(self.part_table["table"]))
        self.part_table["remove"].clicked.connect(lambda: self._remove_row(self.part_table["table"]))

    def _make_category_table(self, headers: list[str], demo: list[str]) -> dict:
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
        for name in demo:
            self._append_row(table, [name])
        return {"group": group, "table": table, "add": add_button, "remove": remove_button}

    def _append_row(self, table: QTableWidget, values: list[str]) -> None:
        row = table.rowCount()
        table.insertRow(row)
        for column, value in enumerate(values):
            item = QTableWidgetItem(value)
            item.setTextAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            table.setItem(row, column, item)

    def _add_row(self, table: QTableWidget) -> None:
        self._append_row(table, [""])

    def _remove_row(self, table: QTableWidget) -> None:
        row = table.currentRow()
        if row < 0:
            QMessageBox.information(self, "提示", "请先选择要删除的行。")
            return
        table.removeRow(row)

    def _populate_demo(self) -> None:
        self.video_tree.clear()
        steps = {"取阀体": ["01.mp4", "02.mp4"], "放O型圈": ["01.mp4"], "拧紧螺丝": ["01.mp4", "02.mp4", "03.mp4"]}
        for step, videos in steps.items():
            parent = QTreeWidgetItem([step])
            for video in videos:
                parent.addChild(QTreeWidgetItem([video]))
            self.video_tree.addTopLevelItem(parent)
        self.video_tree.expandAll()

    def _browse_dir(self) -> None:
        path = QFileDialog.getExistingDirectory(self, "选择项目保存目录")
        if path:
            self.dir_edit.setText(path)

    def _remove_selected_video(self) -> None:
        item = self.video_tree.currentItem()
        if item is None:
            QMessageBox.information(self, "提示", "请先选择要删除的视频。")
            return
        (item.parent() or self.video_tree.invisibleRootItem()).removeChild(item)

    def _placeholder(self, title: str) -> None:
        QMessageBox.information(self, title, "当前为界面骨架，实际功能将在后续接入。")

    # 插入点：项目数据模型（新建/打开/保存、类别表持久化、视频导入）。


if __name__ == "__main__":
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from app.standalone import run_page

    raise SystemExit(run_page(sys.modules[__name__].ProjectPage))
