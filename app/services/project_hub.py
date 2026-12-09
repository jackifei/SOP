"""全局项目状态中心。

用于跨页面共享“当前打开的项目”。项目管理页在创建 / 打开 / 保存项目后调用
project_hub.set_project(project)；视频标注页、零件标注页等订阅
project_hub.project_changed 信号，及时刷新类别下拉与数据目录。

使用方法：
    from app.services.project_hub import project_hub

    # 发布当前项目
    project_hub.set_project(project)

    # 订阅项目变化（其他页面）
    project_hub.project_changed.connect(self._on_project_changed)
"""

from __future__ import annotations

from PyQt6.QtCore import QObject, pyqtSignal

from core.schemas import ProjectInfo


class ProjectHub(QObject):
    """跨页面的当前项目共享对象（单例 project_hub）。"""

    project_changed = pyqtSignal(object)  # 参数为 ProjectInfo 或 None

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._project: ProjectInfo | None = None

    @property
    def project(self) -> ProjectInfo | None:
        """当前项目，未打开时为 None。"""
        return self._project

    def set_project(self, project: ProjectInfo | None) -> None:
        """更新当前项目并广播 project_changed。"""
        self._project = project
        self.project_changed.emit(project)


# 全局单例：全应用共享同一个实例。
project_hub = ProjectHub()

__all__ = ["ProjectHub", "project_hub"]
