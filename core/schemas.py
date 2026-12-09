"""数据契约定义（JSON / NPZ）。

本模块集中定义系统各阶段共享的数据结构，页面与算法都围绕这些契约开发，
避免“页面存一套、算法读另一套”导致返工。

共三份契约：
    1. ProjectInfo      项目配置（产品名/版本/保存目录 + 步骤类别表 + 零件类别表）
    2. VideoAnnotation  视频步骤标注（时间段标注 JSON 的完整字段）
    3. FEATURE_NPZ_SCHEMA 特征 NPZ 的内存布局（features/<video_id>.npz）

使用方法：
    from pathlib import Path
    from core.schemas import ProjectInfo, VideoAnnotation, Step

    # 1) 构造一段视频标注并保存
    ann = VideoAnnotation(
        video="data/videos/取阀体_01.mp4",
        fps=30.0,
        frame_count=900,
        resolution=(1920, 1080),
        steps=[Step(id=0, name="取阀体", start=0.0, end=3.5)],
        class_map={"取阀体": 0},
    )
    ann.to_json(Path("data/annotations/取阀体_01.json"))

    # 2) 读回
    restored = VideoAnnotation.from_json(Path("data/annotations/取阀体_01.json"))
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class Step:
    """一个装配步骤的时间段标注。

    字段含义：
        id    步骤类别 ID，项目内全局唯一，所有视频共用同一张 class_map。
              “取阀体”在任意视频里都必须是同一个 id，否则无法合并训练。
        name  步骤名，如“取阀体”“放O型圈”“拧紧螺丝”。
        start 开始时间（秒）。
        end   结束时间（秒）。
    """

    id: int
    name: str
    start: float
    end: float

    def to_dict(self) -> dict[str, Any]:
        """转为可 JSON 序列化的字典。"""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Step":
        """从字典构造，字段缺失时抛 KeyError 以尽早暴露格式问题。"""
        return cls(
            id=int(data["id"]),
            name=str(data["name"]),
            start=float(data["start"]),
            end=float(data["end"]),
        )


@dataclass
class VideoAnnotation:
    """一段视频的步骤标注，对应磁盘上的一份 JSON 文件。

    JSON 示例（见 to_json 输出）：
        {
          "video": "data/videos/取阀体_01.mp4",
          "fps": 30.0,
          "frame_count": 900,
          "resolution": [1920, 1080],
          "steps": [
            {"id": 0, "name": "取阀体", "start": 0.0, "end": 3.5}
          ],
          "class_map": {"取阀体": 0}
        }
    """

    video: str
    fps: float
    frame_count: int
    resolution: tuple[int, int]
    steps: list[Step] = field(default_factory=list)
    class_map: dict[str, int] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """转为 JSON 字典；resolution 的 tuple 会变成 list 以符合 JSON 规范。"""
        return {
            "video": self.video,
            "fps": float(self.fps),
            "frame_count": int(self.frame_count),
            "resolution": [int(self.resolution[0]), int(self.resolution[1])],
            "steps": [s.to_dict() for s in self.steps],
            "class_map": {k: int(v) for k, v in self.class_map.items()},
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "VideoAnnotation":
        """从 JSON 字典构造。"""
        resolution = data.get("resolution") or [0, 0]
        return cls(
            video=str(data["video"]),
            fps=float(data.get("fps", 0.0)),
            frame_count=int(data.get("frame_count", 0)),
            resolution=(int(resolution[0]), int(resolution[1])),
            steps=[Step.from_dict(s) for s in data.get("steps", [])],
            class_map={str(k): int(v) for k, v in data.get("class_map", {}).items()},
        )

    def to_json(self, path: Path) -> Path:
        """保存为 UTF-8 JSON，并返回写入路径。

        使用方法：
            ann.to_json(Path("data/annotations/取阀体_01.json"))
        """
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(self.to_dict(), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return path

    @classmethod
    def from_json(cls, path: Path) -> "VideoAnnotation":
        """从 UTF-8 JSON 读回标注。

        使用方法：
            ann = VideoAnnotation.from_json(Path("data/annotations/取阀体_01.json"))
        """
        return cls.from_dict(json.loads(path.read_text(encoding="utf-8")))


@dataclass
class VideoItem:
    """项目中的一条视频记录。

    字段含义：
        path  相对项目 root_dir 的路径，如 data/videos/01.mp4
        step  所属步骤类别；空字符串表示“未分类”。
              注意：step 只作为采集时的默认分类，最终帧级步骤归属以视频标注为准。
    """

    path: str
    step: str = ""

    def to_dict(self) -> dict[str, Any]:
        """转为可 JSON 序列化的字典。"""
        return {"path": self.path, "step": self.step}

    @classmethod
    def from_dict(cls, data: Any) -> "VideoItem":
        """从字典或旧版纯字符串构造（兼容早期 project.json 的 videos 格式）。"""
        if isinstance(data, str):
            return cls(path=data, step="")
        return cls(path=str(data.get("path", "")), step=str(data.get("step", "")))


@dataclass
class ProjectInfo:
    """项目配置：产品信息 + 两套类别表（步骤 / 零件）。

    对应 configs/default.yaml 与“项目管理”页的配置结构，
    持久化为项目根目录下的 project.json。

    字段含义：
        name         产品名_版本，如“阀体装配_v1”
        version      版本号
        root_dir     项目根目录（project.json 所在目录）
        step_classes 步骤类别表（全局唯一、语义统一）
        part_classes 零件类别表（全局唯一）
        videos       视频记录列表（路径 + 所属步骤类别）
    """

    name: str = ""
    version: str = ""
    root_dir: str = ""
    step_classes: list[str] = field(default_factory=list)
    part_classes: list[str] = field(default_factory=list)
    videos: list[VideoItem] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        """转为 JSON 字典。"""
        return {
            "name": self.name,
            "version": self.version,
            "root_dir": self.root_dir,
            "step_classes": [str(x) for x in self.step_classes],
            "part_classes": [str(x) for x in self.part_classes],
            "videos": [v.to_dict() for v in self.videos],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ProjectInfo":
        """从 JSON 字典构造。"""
        return cls(
            name=str(data.get("name", "")),
            version=str(data.get("version", "")),
            root_dir=str(data.get("root_dir", "")),
            step_classes=[str(x) for x in data.get("step_classes", [])],
            part_classes=[str(x) for x in data.get("part_classes", [])],
            videos=[VideoItem.from_dict(x) for x in data.get("videos", [])],
        )

    def to_json(self, path: Path) -> Path:
        """保存为 UTF-8 JSON（默认写到 <root_dir>/project.json）。

        使用方法：
            project.to_json(Path(project.root_dir) / "project.json")
        """
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(self.to_dict(), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return path

    @classmethod
    def from_json(cls, path: Path) -> "ProjectInfo":
        """从 UTF-8 JSON 读回项目配置。

        使用方法：
            project = ProjectInfo.from_json(Path("D:/projects/阀体装配_v1/project.json"))
        """
        return cls.from_dict(json.loads(path.read_text(encoding="utf-8")))


# 特征 NPZ 契约：features/<video_id>.npz 内的固定键与形状约定。
# 说明文字以注释形式保留在字典内，便于 IDE 提示与文档生成。
FEATURE_NPZ_SCHEMA: dict[str, str] = {
    "feat": "float32 数组，形状 (T, D)，T 为帧数，D 为固定特征维度（约 300）",
    "labels": "int64 数组，形状 (T,)，逐帧步骤类别；未标注帧为 -1",
    "frame_idx": "int64 数组，形状 (T,)，每条特征对应的原始帧号",
}

__all__ = [
    "FEATURE_NPZ_SCHEMA",
    "ProjectInfo",
    "Step",
    "VideoItem",
    "VideoAnnotation",
]
