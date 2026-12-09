"""项目管理服务：负责项目配置的创建、打开、保存，以及视频文件管理。

本服务是“项目管理页”与磁盘之间的桥梁，所有读写都围绕
core.schemas.ProjectInfo 这一份数据契约进行。

项目在磁盘上的结构：
    <base_dir>/<项目名>/
    ├── project.json          # 项目配置（ProjectInfo 序列化结果）
    └── data/videos/          # 导入的视频文件（复制进来，统一管理）

使用方法：
    from pathlib import Path
    from app.services.project_service import ProjectService

    svc = ProjectService()

    # 1) 新建项目
    project = svc.create_project("阀体装配_v1", "1.0.0", Path("D:/projects"))

    # 2) 导入视频（会复制到 <项目>/data/videos/ 下）
    svc.import_videos(project, [Path("a.mp4"), Path("b.mp4")])

    # 3) 保存项目配置
    svc.save_project(project)

    # 4) 重新打开（可传项目目录或 project.json 路径）
    project2 = svc.open_project(Path("D:/projects/阀体装配_v1"))
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from core.schemas import ProjectInfo, VideoItem


class ProjectService:
    """项目配置与视频文件的服务类。"""

    # 项目配置文件固定文件名，打开项目时按此名称定位。
    PROJECT_FILE = "project.json"
    # 视频统一放在项目目录下的 data/videos/，与 configs/default.yaml 的 paths.videos 保持一致。
    VIDEOS_DIR = Path("data") / "videos"

    def __init__(self) -> None:
        # 已建项目索引放在应用根目录 data/ 下（运行期数据，不进 Git）。
        self.app_root = Path(__file__).resolve().parents[2]
        self.index_path = self.app_root / "data" / "projects_index.json"

    def create_project(self, name: str, version: str, base_dir: Path) -> ProjectInfo:
        """在 base_dir 下新建一个以 name 命名的项目目录，并写入初始 project.json。

        参数：
            name     项目名（产品名_版本），目录名将使用它，不能为空。
            version  版本号。
            base_dir 存放项目的父目录，必须已存在。

        返回：
            新建的 ProjectInfo 对象（已落盘）。

        异常：
            ValueError：名称/目录非法，或同名项目已存在。
        """
        name = (name or "").strip()
        version = (version or "").strip()
        if not name:
            raise ValueError("项目名称不能为空。")
        base_dir = Path(base_dir)
        if not base_dir.is_dir():
            raise ValueError("保存目录不存在，请先选择有效目录。")

        root = base_dir / name
        if root.exists():
            raise ValueError(f"项目目录已存在：{root}")

        root.mkdir(parents=True, exist_ok=False)
        project = ProjectInfo(
            name=name,
            version=version,
            root_dir=str(root),
            step_classes=[],
            part_classes=[],
            videos=[],
        )
        self.save_project(project)
        self.register_project(project)
        return project

    def save_project(self, project: ProjectInfo) -> Path:
        """把项目配置写回 <root_dir>/project.json，并返回写入路径。"""
        root = Path(project.root_dir)
        root.mkdir(parents=True, exist_ok=True)
        return project.to_json(root / self.PROJECT_FILE)

    def open_project(self, path: Path) -> ProjectInfo:
        """打开项目。path 可传项目目录或 project.json 文件路径。

        异常：
            FileNotFoundError：找不到 project.json。
        """
        path = Path(path)
        if path.is_dir():
            path = path / self.PROJECT_FILE
        if not path.is_file():
            raise FileNotFoundError(f"找不到项目文件：{path}")
        project = ProjectInfo.from_json(path)
        self.register_project(project)
        return project

    def import_videos(self, project: ProjectInfo, files: list[Path], step: str = "") -> list[str]:
        """把视频文件复制到 <root_dir>/data/videos/ 下，并登记到 project.videos。

        参数：
            step  本次导入视频的“所属步骤类别”，空字符串表示未分类。

        说明：
            - 同名文件自动加序号（name_1.ext、name_2.ext），不会覆盖已有文件；
            - 只记录相对 project.root_dir 的路径，方便项目整体迁移。

        返回：
            本次实际导入的相对路径列表（重复导入同一文件会跳过）。
        """
        dest_root = Path(project.root_dir) / self.VIDEOS_DIR
        dest_root.mkdir(parents=True, exist_ok=True)

        imported: list[str] = []
        for file in files:
            src = Path(file)
            if not src.is_file():
                continue

            dest = dest_root / src.name
            if dest.exists():
                # 同名文件已存在：加序号，避免覆盖。
                stem, suffix = src.stem, src.suffix
                index = 1
                while dest.exists():
                    dest = dest_root / f"{stem}_{index}{suffix}"
                    index += 1

            shutil.copy2(src, dest)
            rel = str(dest.relative_to(Path(project.root_dir)))
            if rel not in [v.path for v in project.videos]:
                project.videos.append(VideoItem(path=rel, step=step))
                imported.append(rel)
        return imported

    def remove_video(self, project: ProjectInfo, rel_path: str, delete_file: bool = False) -> None:
        """从项目配置中移除一个视频；delete_file=True 时同时删除磁盘文件。

        默认不删除文件，只从列表移除，避免误删用户数据。
        """
        project.videos = [v for v in project.videos if v.path != rel_path]
        if delete_file:
            full = Path(project.root_dir) / rel_path
            if full.is_file():
                full.unlink()

    def video_absolute_path(self, project: ProjectInfo, rel_path: str) -> Path:
        """把项目内的相对视频路径解析为绝对路径。"""
        return Path(project.root_dir) / rel_path

    # ------------------------------------------------------------------
    # 已建项目索引（供“项目下拉选择”使用）
    # ------------------------------------------------------------------
    def register_project(self, project: ProjectInfo) -> None:
        """把项目 root_dir 登记进索引，最近使用的排在最前。"""
        entries = self._load_index()
        root = project.root_dir
        entries = [e for e in entries if e != root]
        entries.insert(0, root)
        self._save_index(entries)

    def list_known_projects(self) -> list[ProjectInfo]:
        """返回索引里仍然可读的项目列表（最近使用在前）。

        说明：
            - 索引里可能残留已删除或不可访问的目录（例如临时目录），
              这里会跳过并顺手修剪，避免下次遍历再报错；
            - 读取失败（无权限 / 文件损坏）的条目一律忽略，不阻断启动。
        """
        projects: list[ProjectInfo] = []
        valid_roots: list[str] = []
        for root in self._load_index():
            path = Path(root) / self.PROJECT_FILE
            try:
                project = ProjectInfo.from_json(path)
            except (OSError, json.JSONDecodeError, KeyError, ValueError):
                continue
            projects.append(project)
            valid_roots.append(root)
        # 修剪掉失效条目，保持索引干净。
        if valid_roots != self._load_index():
            self._save_index(valid_roots)
        return projects

    def scan_projects(self, base_dir: Path) -> list[ProjectInfo]:
        """扫描指定目录下的项目，并自动登记进索引。

        扫描范围：
            - base_dir 本身（若它就是一个项目目录，含 project.json）
            - base_dir 下的一级子目录（对应“<保存目录>/<项目名>/project.json”结构）

        参数：
            base_dir  用户通过“浏览”选定的目录。

        返回：
            找到的 ProjectInfo 列表；不可读 / 损坏的目录会被跳过。
        """
        base_dir = Path(base_dir)
        if not base_dir.is_dir():
            return []

        try:
            children = [p for p in base_dir.iterdir() if p.is_dir()]
        except OSError:
            children = []
        candidates = [base_dir] + children

        found: list[ProjectInfo] = []
        for cand in candidates:
            try:
                path = cand / self.PROJECT_FILE
                if not path.is_file():
                    continue
                project = ProjectInfo.from_json(path)
            except (OSError, json.JSONDecodeError, KeyError, ValueError):
                continue
            found.append(project)
            self.register_project(project)
        return found

    def _load_index(self) -> list[str]:
        """读取项目索引，损坏或不存在时返回空列表。"""
        if not self.index_path.exists():
            return []
        try:
            data = json.loads(self.index_path.read_text(encoding="utf-8"))
            return [str(x) for x in data] if isinstance(data, list) else []
        except (OSError, json.JSONDecodeError):
            return []

    def _save_index(self, entries: list[str]) -> None:
        """把项目索引写回磁盘。"""
        self.index_path.parent.mkdir(parents=True, exist_ok=True)
        self.index_path.write_text(
            json.dumps(entries, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )


__all__ = ["ProjectService"]
