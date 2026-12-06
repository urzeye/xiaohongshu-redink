"""原子文件写入与进程内路径锁工具。"""

from __future__ import annotations

import json
import os
import tempfile
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator, Union

import yaml

PathLike = Union[str, Path]

_LOCKS_GUARD = threading.Lock()
_PATH_LOCKS: dict[str, threading.RLock] = {}


def _canonical_key(path: PathLike) -> str:
    """将路径归一化为锁键，确保同路径的不同写法共享同一把锁。"""
    return os.path.realpath(os.path.abspath(os.fspath(path)))


def get_path_lock(path: PathLike) -> threading.RLock:
    """获取指定路径对应的进程内可重入锁。"""
    key = _canonical_key(path)
    with _LOCKS_GUARD:
        lock = _PATH_LOCKS.get(key)
        if lock is None:
            lock = threading.RLock()
            _PATH_LOCKS[key] = lock
        return lock


@contextmanager
def locked_path(path: PathLike) -> Iterator[threading.RLock]:
    """路径级并发保护上下文（用于保护 read-modify-write 全过程）。"""
    lock = get_path_lock(path)
    with lock:
        yield lock


def atomic_write_text(path: PathLike, content: str, encoding: str = "utf-8") -> Path:
    """原子写入文本文件（进程内路径锁 + 同目录临时文件 + os.replace）。"""
    target = Path(path)
    with locked_path(target):
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp_path: str | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding=encoding,
                dir=str(target.parent),
                prefix=f".{target.name}.",
                suffix=".tmp",
                delete=False,
            ) as tmp_file:
                tmp_path = tmp_file.name
                tmp_file.write(content)
                tmp_file.flush()
                os.fsync(tmp_file.fileno())
            os.replace(tmp_path, target)
            tmp_path = None
        finally:
            if tmp_path and os.path.exists(tmp_path):
                try:
                    os.unlink(tmp_path)
                except OSError:
                    pass
    return target


def atomic_write_json(path: PathLike, data: Any, *, indent: int = 2) -> Path:
    """原子写入 JSON 文件。"""
    serialized = json.dumps(data, ensure_ascii=False, indent=indent)
    return atomic_write_text(path, serialized, encoding="utf-8")


def atomic_write_yaml(path: PathLike, data: Any) -> Path:
    """原子写入 YAML 文件。"""
    serialized = yaml.safe_dump(
        data,
        allow_unicode=True,
        default_flow_style=False,
        sort_keys=False,
    )
    return atomic_write_text(path, serialized, encoding="utf-8")
