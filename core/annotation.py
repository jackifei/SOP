"""标注数据处理工具。

与 core.schemas.VideoAnnotation 配套，负责：
    1. 标注合法性校验（时间段、class_map 一致性）
    2. 把“时间段标注”展开为“逐帧标签”（未标注帧记为 -1）
    3. 由步骤名列表生成统一的 class_map

使用方法：
    from core.annotation import expand_to_frame_labels, validate_annotation
    from core.schemas import VideoAnnotation, Step

    ann = VideoAnnotation(
        video="data/videos/01.mp4",
        fps=30.0,
        frame_count=900,
        resolution=(1920, 1080),
        steps=[Step(id=0, name="取阀体", start=0.0, end=3.0)],
        class_map={"取阀体": 0},
    )
    errors = validate_annotation(ann)      # 空列表表示通过
    labels = expand_to_frame_labels(ann)   # [0,0,...,-1,...]
"""

from __future__ import annotations

from .schemas import Step, VideoAnnotation


def validate_annotation(ann: VideoAnnotation) -> list[str]:
    """校验标注，返回错误信息列表；空列表表示校验通过。

    校验项：
        - fps 必须大于 0
        - 每个步骤的 start < end，且不超出视频时长
        - 步骤名与 class_map 保持一致（名字存在且 id 对应）
        - 步骤按时间升序排列
    """
    errors: list[str] = []
    if ann.fps <= 0:
        errors.append("fps 必须大于 0。")
        return errors

    duration = ann.frame_count / ann.fps
    for step in ann.steps:
        if step.name not in ann.class_map:
            errors.append(f"步骤“{step.name}”不在 class_map 中。")
        elif ann.class_map[step.name] != step.id:
            errors.append(f"步骤“{step.name}”的 id 与 class_map 不一致。")
        if step.start < 0:
            errors.append(f"步骤“{step.name}”起点为负。")
        if step.end <= step.start:
            errors.append(f"步骤“{step.name}”的结束时间必须大于开始时间。")
        if step.end > duration + 1e-6:
            errors.append(f"步骤“{step.name}”结束时间超出视频时长。")

    starts = [s.start for s in ann.steps]
    if starts != sorted(starts):
        errors.append("步骤应按开始时间升序排列。")
    return errors


def expand_to_frame_labels(ann: VideoAnnotation) -> list[int]:
    """把时间段标注展开为逐帧标签列表。

    返回一个长度为 frame_count 的列表：
        - 属于某步骤的帧填该步骤 id
        - 未被标注的帧填 -1（训练时忽略）

    帧号范围取 [round(start*fps), round(end*fps))，与标注 UI 的“起点/终点”对应。
    """
    labels = [-1] * max(0, int(ann.frame_count))
    if ann.fps <= 0:
        return labels

    for step in ann.steps:
        start_frame = max(0, int(round(step.start * ann.fps)))
        end_frame = min(len(labels), int(round(step.end * ann.fps)))
        for frame in range(start_frame, end_frame):
            labels[frame] = step.id
    return labels


def build_class_map(step_names: list[str]) -> dict[str, int]:
    """由步骤名列表生成统一的 class_map（按出现顺序编号，去重保持顺序）。"""
    result: dict[str, int] = {}
    for name in step_names:
        if name and name not in result:
            result[name] = len(result)
    return result


__all__ = ["build_class_map", "expand_to_frame_labels", "validate_annotation"]
