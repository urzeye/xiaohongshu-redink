"""路径安全与标识片段校验工具，防止路径穿越攻击。"""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any, Union

PathLike = Union[str, Path]

# 仅允许安全标识符字符（字母、数字、点、下划线、连字符）
SAFE_ID_RE = re.compile(r"^[A-Za-z0-9._-]+$")


def validate_safe_id(value: Any, field_name: str = "id", max_length: int = 128) -> str:
    """
    校验路径标识符片段（如 task_id / record_id / framework_id / filename）。

    拦截空值、`.`/`..`、`..` 子串、路径分隔符、空字节及非法字符。
    """
    if not isinstance(value, str):
        raise ValueError(f"{field_name} 必须是字符串")

    cleaned = value.strip()
    if not cleaned or cleaned in {".", ".."}:
        raise ValueError(f"{field_name} 无效")
    if len(cleaned) > max_length:
        raise ValueError(f"{field_name} 长度超出限制")
    if "\x00" in cleaned or ".." in cleaned:
        raise ValueError(f"{field_name} 包含非法路径序列")
    for sep in ("/", "\\", os.path.sep, os.path.altsep):
        if sep and sep in cleaned:
            raise ValueError(f"{field_name} 不能包含路径分隔符")
    if not SAFE_ID_RE.match(cleaned):
        raise ValueError(f"{field_name} 包含非法字符")
    return cleaned


def resolve_within(base_dir: PathLike, *parts: str) -> Path:
    """
    将子路径安全解析并限制在 base_dir 沙箱目录内部。

    若解析后路径越界（如通过 .. 或符号链接逃逸），抛出 ValueError。
    """
    base_resolved = Path(base_dir).resolve()
    candidate = base_resolved
    for part in parts:
        if not isinstance(part, str) or not part:
            raise ValueError("路径片段无效")
        if "\x00" in part:
            raise ValueError("路径包含非法空字节")
        candidate = candidate / part

    candidate_resolved = candidate.resolve()
    if not candidate_resolved.is_relative_to(base_resolved):
        raise ValueError("路径非法：禁止越界访问基准目录")
    return candidate_resolved


def get_concepts_output_dir(task_id: str) -> Path:
    """根据校验后的 task_id 计算概念图安全输出目录（遵循 REDINK_DATA_DIR）。"""
    safe_task_id = validate_safe_id(task_id, "task_id")
    data_dir_env = os.getenv("REDINK_DATA_DIR")
    if data_dir_env:
        base_dir = Path(data_dir_env) / "output" / "concepts"
    else:
        project_root = Path(os.getenv("REDINK_ROOT") or Path(__file__).resolve().parents[2])
        base_dir = project_root / "output" / "concepts"
    return resolve_within(base_dir, safe_task_id)
