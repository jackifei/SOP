"""core 包：装配视频 SOP 训练系统的核心算法与数据处理模块。

本包与界面（app/）解耦，所有模块只做数据/算法处理，不依赖 PyQt 控件，
因此可以单独用命令行或单元测试调用，也方便后续打包或上服务端。

计划包含的模块（按接入顺序）：
    schemas.py     数据契约（本阶段已实现）
    video.py       视频解码、抽帧、seek（阶段3）
    annotation.py  标注 JSON 读写、时间段展开为逐帧标签（阶段3）
    detection.py   YOLOv26 零件检测（阶段5）
    pose.py        YOLOv26-pose 人体姿态（阶段5）
    hands.py       MediaPipe Hands 手部关键点（阶段5）
    features.py    逐帧特征向量拼接 + NPZ 序列化（阶段5）
    postprocess.py 推理后处理：平滑/最短片段/步骤合并/偏差检测（阶段7）

使用方法：
    # 当前可用的数据契约：
    from core.schemas import ProjectInfo, VideoAnnotation, Step

    # 阶段3 起可用的视频读取（当前尚未接入）：
    # from core.video import VideoReader
    # reader = VideoReader("data/videos/01.mp4")
    # frame = reader.read_frame(30)
"""

# 数据契约是本包最先对外的稳定接口，显式导出，便于 `from core import ...`。
from .schemas import (
    FEATURE_NPZ_SCHEMA,
    ProjectInfo,
    Step,
    VideoItem,
    VideoAnnotation,
)
from .annotation import build_class_map, expand_to_frame_labels, validate_annotation
from .video import VideoReader

__all__ = [
    "FEATURE_NPZ_SCHEMA",
    "ProjectInfo",
    "Step",
    "VideoItem",
    "VideoAnnotation",
    "VideoReader",
    "build_class_map",
    "expand_to_frame_labels",
    "validate_annotation",
]
