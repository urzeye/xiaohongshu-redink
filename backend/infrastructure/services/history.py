"""
历史记录服务

负责管理绘本生成历史记录的存储、查询、更新和删除。
支持草稿、生成中、完成等多种状态流转。

存储模式：
- local: 本地文件存储（默认）
- supabase: Supabase 云存储

通过环境变量 HISTORY_STORAGE_MODE 控制存储模式。
"""

import os
import json
import uuid
import logging
from datetime import datetime
from typing import Dict, List, Optional, Any
from pathlib import Path
from enum import Enum

from backend.infrastructure.history import (
    HistoryStorageAdapterProtocol,
    create_history_storage_adapter,
)
from backend.utils.file_utils import atomic_write_json, locked_path
from backend.utils.path_safety import resolve_within, validate_safe_id

logger = logging.getLogger(__name__)

# 存储模式常量
STORAGE_MODE_LOCAL = "local"
STORAGE_MODE_SUPABASE = "supabase"
STORAGE_MODE_DATABASE = "database"


class RecordStatus:
    """历史记录状态常量"""
    DRAFT = "draft"          # 草稿：已创建大纲，未开始生成
    GENERATING = "generating"  # 生成中：正在生成图片
    PARTIAL = "partial"       # 部分完成：有部分图片生成
    COMPLETED = "completed"   # 已完成：所有图片已生成
    ERROR = "error"          # 错误：生成过程中出现错误


def _default_content() -> Dict[str, Any]:
    """默认内容结构（用于标题/文案/标签）"""
    return {
        "titles": [],
        "copywriting": "",
        "tags": []
    }


def _normalize_content(content: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """规范化 content 字段，保证结构稳定"""
    if not isinstance(content, dict):
        return _default_content()

    titles = content.get("titles", [])
    copywriting = content.get("copywriting", "")
    tags = content.get("tags", [])

    if isinstance(titles, str):
        titles = [titles]
    elif not isinstance(titles, list):
        titles = []

    if not isinstance(copywriting, str):
        copywriting = str(copywriting) if copywriting is not None else ""

    if isinstance(tags, str):
        tags = [t.strip() for t in tags.split(",") if t.strip()]
    elif not isinstance(tags, list):
        tags = []

    return {
        "titles": titles,
        "copywriting": copywriting,
        "tags": tags
    }


class HistoryService:
    def __init__(self):
        """
        初始化历史记录服务

        根据 HISTORY_STORAGE_MODE 环境变量选择存储模式：
        - local: 本地文件存储（默认）
        - supabase: Supabase 云存储
        """
        # 存储模式（默认为本地）
        self.storage_mode = os.getenv("HISTORY_STORAGE_MODE", STORAGE_MODE_LOCAL).strip().lower()
        logger.info(f"历史记录服务初始化，存储模式: {self.storage_mode}")

        # 本地存储相关配置
        data_dir_env = os.getenv("REDINK_DATA_DIR")
        if data_dir_env:
            self.history_dir = os.path.join(data_dir_env, "history")
        else:
            self.history_dir = os.path.join(
                os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__)))),
                "history"
            )

        if self.storage_mode == STORAGE_MODE_LOCAL:
            os.makedirs(self.history_dir, exist_ok=True)
            self.index_file = os.path.join(self.history_dir, "index.json")
            self._init_index()

        self.storage_adapter: HistoryStorageAdapterProtocol = create_history_storage_adapter(
            self.storage_mode,
            self,
        )

    @property
    def is_supabase_mode(self) -> bool:
        """是否使用 Supabase 存储模式"""
        return self.storage_mode == STORAGE_MODE_SUPABASE

    @property
    def is_database_mode(self) -> bool:
        """是否使用数据库存储模式。"""
        return self.storage_mode in {STORAGE_MODE_DATABASE, "sqlalchemy", "db"}

    def _init_index(self) -> None:
        """初始化索引文件（持锁 + 原子写）。"""
        with locked_path(self.index_file):
            if not os.path.exists(self.index_file):
                atomic_write_json(self.index_file, {"records": []})

    def _load_index(self) -> Dict:
        """加载索引文件。"""
        with locked_path(self.index_file):
            try:
                with open(self.index_file, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                return {"records": []}

    def _save_index(self, index: Dict) -> None:
        """原子保存索引文件。"""
        atomic_write_json(self.index_file, index)

    def _get_record_path(self, record_id: str) -> str:
        """获取经安全校验的历史记录文件路径，防止路径穿越。"""
        safe_id = validate_safe_id(record_id, "record_id")
        return str(resolve_within(self.history_dir, f"{safe_id}.json"))

    def create_record(
        self,
        topic: str,
        outline: Dict,
        task_id: Optional[str] = None,
        content: Optional[Dict] = None
    ) -> str:
        """
        创建新的历史记录

        初始状态为 draft（草稿），表示大纲已创建但尚未开始生成图片。

        Args:
            topic: 绘本主题/标题
            outline: 大纲内容，包含 pages 数组等信息
            task_id: 关联的生成任务 ID（可选）
            content: 生成的内容（可选），包含 titles/copywriting/tags

        Returns:
            str: 新创建的记录 ID（UUID 格式）

        状态流转：
            新建 -> draft（草稿状态）
        """
        return self.storage_adapter.create_record(topic, outline, task_id, content)

    def _create_record_supabase(
        self,
        topic: str,
        outline: Dict,
        task_id: Optional[str],
        content: Optional[Dict] = None
    ) -> str:
        """Supabase 模式：创建历史记录"""
        from backend.utils.supabase_client import create_history_record as sb_create
        from backend.utils.supabase_client import update_history_record as sb_update

        page_count = len(outline.get("pages", []))
        result = sb_create(
            title=topic,
            topic=topic,
            task_id=task_id,
            outline=outline,
            images=[],
            thumbnail=None,
            status=RecordStatus.DRAFT,
            page_count=page_count
        )

        if result.get("success") and result.get("record"):
            record_id = result["record"].get("id")

            # 尝试单独写入 content 字段（兼容未迁移该列的旧表结构）
            if content is not None:
                content_result = sb_update(record_id, {"content": _normalize_content(content)})
                if not content_result.get("success"):
                    logger.warning(
                        f"Supabase 历史记录 content 写入失败（已忽略，不影响主流程）: "
                        f"record_id={record_id}, error={content_result.get('error', 'unknown')}"
                    )

            logger.info(f"Supabase 创建历史记录成功: {record_id}")
            return record_id
        else:
            error = result.get("error", "未知错误")
            logger.error(f"Supabase 创建历史记录失败: {error}")
            raise Exception(f"创建历史记录失败: {error}")

    def _create_record_local(
        self,
        topic: str,
        outline: Dict,
        task_id: Optional[str],
        content: Optional[Dict] = None
    ) -> str:
        """本地模式：创建历史记录"""
        # 生成唯一记录 ID
        record_id = str(uuid.uuid4())
        now = datetime.now().isoformat()

        # 创建完整的记录对象
        record = {
            "id": record_id,
            "title": topic,
            "created_at": now,
            "updated_at": now,
            "outline": outline,  # 保存完整的大纲数据
            "content": _normalize_content(content),
            "images": {
                "task_id": task_id,
                "generated": []  # 初始无生成图片
            },
            "status": RecordStatus.DRAFT,  # 初始状态：草稿
            "thumbnail": None  # 初始无缩略图
        }

        if task_id is not None and str(task_id).strip():
            task_id = validate_safe_id(str(task_id), "task_id")

        # 保存完整记录到独立文件并原子更新索引（持锁防并发 Lost Update）
        record_path = self._get_record_path(record_id)
        with locked_path(self.index_file):
            atomic_write_json(record_path, record)

            index = self._load_index()
            index["records"].insert(0, {
                "id": record_id,
                "title": topic,
                "created_at": now,
                "updated_at": now,
                "status": RecordStatus.DRAFT,
                "thumbnail": None,
                "page_count": len(outline.get("pages", [])),
                "task_id": task_id
            })
            self._save_index(index)

        return record_id

    def get_record(self, record_id: str) -> Optional[Dict]:
        """
        获取历史记录详情

        Args:
            record_id: 记录 ID

        Returns:
            Optional[Dict]: 记录详情，如果不存在则返回 None

        返回数据包含：
            - id: 记录 ID
            - title: 标题
            - created_at: 创建时间
            - updated_at: 更新时间
            - outline: 大纲内容
            - images: 图片信息（task_id 和 generated 列表）
            - status: 当前状态
            - thumbnail: 缩略图文件名
        """
        return self.storage_adapter.get_record(record_id)

    def _get_record_supabase(self, record_id: str) -> Optional[Dict]:
        """Supabase 模式：获取历史记录"""
        from backend.utils.supabase_client import get_history_record as sb_get

        result = sb_get(record_id)
        if result.get("success") and result.get("record"):
            record = result["record"]
            # 转换格式以兼容本地模式
            return self._convert_supabase_record(record)
        return None

    def _auto_recover_task_for_record(self, record: Dict) -> Optional[Dict[str, Any]]:
        """在 task_id 缺失时尝试从本地 history 目录中匹配挽救已生成的任务图片"""
        try:
            pages = record.get("outline", {}).get("pages", [])
            page_count = len(pages) if isinstance(pages, list) else 0
            if page_count == 0:
                return None

            # 获取所有已经被其他记录占用的 task_id，防止抢占其他记录的任务图片
            claimed_task_ids = set()
            try:
                if os.path.exists(self.index_file):
                    with open(self.index_file, "r", encoding="utf-8") as f:
                        idx_data = json.load(f)
                        records_list = idx_data if isinstance(idx_data, list) else idx_data.get("records", [])
                        for item in records_list:
                            if item.get("id") != record.get("id") and item.get("task_id"):
                                claimed_task_ids.add(item.get("task_id"))
            except Exception as e:
                logger.warning(f"读取历史索引失败: {e}")

            candidate_dirs = []
            for entry in os.scandir(self.history_dir):
                if entry.is_dir() and entry.name.startswith("task_"):
                    if entry.name in claimed_task_ids:
                        continue
                    if os.path.exists(os.path.join(entry.path, "0.png")):
                        stat = entry.stat()
                        candidate_dirs.append((entry.name, entry.path, stat.st_mtime))

            if not candidate_dirs:
                return None

            candidate_dirs.sort(key=lambda x: x[2], reverse=True)
            for task_id, task_path, _ in candidate_dirs:
                generated = []
                for idx in range(page_count):
                    img_name = f"{idx}.png"
                    if os.path.exists(os.path.join(task_path, img_name)):
                        generated.append(img_name)
                    else:
                        generated.append("")
                if any(bool(g) for g in generated):
                    return {
                        "task_id": task_id,
                        "generated": generated
                    }
            return None
        except Exception as e:
            logger.warning(f"自动挽救历史任务图片失败: {e}")
            return None

    def _get_record_local(self, record_id: str) -> Optional[Dict]:
        """本地模式：获取历史记录"""
        record_path = self._get_record_path(record_id)

        if not os.path.exists(record_path):
            return None

        try:
            with open(record_path, "r", encoding="utf-8") as f:
                record = json.load(f)
                # 兼容旧记录：补齐 content 结构
                record["content"] = _normalize_content(record.get("content"))

                # 自动挽救缺失 task_id 的图片数据（草稿不自动挂载他人任务）
                images_info = record.get("images")
                status = record.get("status")
                if status != "draft" and (not isinstance(images_info, dict) or not images_info.get("task_id")):
                    recovered = self._auto_recover_task_for_record(record)
                    if recovered:
                        record["images"] = recovered
                        if not record.get("thumbnail") and recovered.get("generated"):
                            first_img = next((g for g in recovered["generated"] if g), None)
                            if first_img:
                                record["thumbnail"] = f"thumb_{first_img}"
                return record
        except Exception:
            return None

    def _convert_supabase_record(self, record: Dict) -> Dict:
        """将 Supabase 记录格式转换为本地格式"""
        return {
            "id": record.get("id"),
            "title": record.get("title"),
            "created_at": record.get("created_at"),
            "updated_at": record.get("updated_at"),
            "outline": record.get("outline", {}),
            "images": {
                "task_id": record.get("task_id"),
                "generated": record.get("images", [])
            },
            "content": _normalize_content(record.get("content")),
            "status": record.get("status"),
            "thumbnail": record.get("thumbnail")
        }

    def record_exists(self, record_id: str) -> bool:
        """
        检查历史记录是否存在

        Args:
            record_id: 记录 ID

        Returns:
            bool: 记录是否存在
        """
        return self.storage_adapter.record_exists(record_id)

    def update_record(
        self,
        record_id: str,
        outline: Optional[Dict] = None,
        images: Optional[Dict] = None,
        status: Optional[str] = None,
        thumbnail: Optional[str] = None,
        content: Optional[Dict] = None
    ) -> bool:
        """
        更新历史记录

        支持部分更新，只更新提供的字段。
        每次更新都会自动刷新 updated_at 时间戳。

        Args:
            record_id: 记录 ID
            outline: 大纲内容（可选，用于修改大纲）
            images: 图片信息（可选，包含 task_id 和 generated 列表）
            status: 状态（可选）
            thumbnail: 缩略图文件名（可选）
            content: 生成内容（可选，包含 titles/copywriting/tags）

        Returns:
            bool: 更新是否成功，记录不存在时返回 False

        状态流转说明：
            draft -> generating: 开始生成图片
            generating -> partial: 部分图片生成完成
            generating -> completed: 所有图片生成完成
            generating -> error: 生成过程出错
            partial -> generating: 继续生成剩余图片
            partial -> completed: 剩余图片生成完成
        """
        return self.storage_adapter.update_record(
            record_id,
            outline=outline,
            images=images,
            status=status,
            thumbnail=thumbnail,
            content=content,
        )

    def _update_record_supabase(
        self,
        record_id: str,
        outline: Optional[Dict] = None,
        images: Optional[Dict] = None,
        status: Optional[str] = None,
        thumbnail: Optional[str] = None,
        content: Optional[Dict] = None
    ) -> bool:
        """Supabase 模式：更新历史记录"""
        from backend.utils.supabase_client import update_history_record as sb_update

        # 构建更新数据
        data = {}
        if outline is not None:
            data["outline"] = outline
            data["page_count"] = len(outline.get("pages", []))
        if images is not None:
            data["images"] = images.get("generated", [])
            if images.get("task_id"):
                data["task_id"] = images.get("task_id")
        if status is not None:
            data["status"] = status
        if thumbnail is not None:
            data["thumbnail"] = thumbnail
        if content is not None:
            data["content"] = _normalize_content(content)

        if not data:
            return True  # 没有要更新的数据

        result = sb_update(record_id, data)
        if result.get("success", False):
            return True

        # 兼容旧 Supabase 表结构：若 content 列不存在，退化为不写 content
        if content is not None and "content" in data:
            fallback_data = dict(data)
            fallback_data.pop("content", None)
            if fallback_data:
                fallback_result = sb_update(record_id, fallback_data)
                if fallback_result.get("success", False):
                    logger.warning(
                        f"Supabase history_records 可能不支持 content 列，已跳过 content 字段: "
                        f"record_id={record_id}"
                    )
                    return True

        return False

    def _update_record_local(
        self,
        record_id: str,
        outline: Optional[Dict] = None,
        images: Optional[Dict] = None,
        status: Optional[str] = None,
        thumbnail: Optional[str] = None,
        content: Optional[Dict] = None
    ) -> bool:
        """本地模式：更新历史记录（全程持锁 + 原子写防并发 Lost Update）。"""
        if isinstance(images, dict) and images.get("task_id"):
            validate_safe_id(str(images["task_id"]), "task_id")

        with locked_path(self.index_file):
            record = self._get_record_local(record_id)
            if not record:
                return False

            now = datetime.now().isoformat()
            record["updated_at"] = now

            if outline is not None:
                record["outline"] = outline
            if images is not None:
                record["images"] = images
            if status is not None:
                record["status"] = status
            if thumbnail is not None:
                record["thumbnail"] = thumbnail
            if content is not None:
                record["content"] = _normalize_content(content)

            record_path = self._get_record_path(record_id)
            atomic_write_json(record_path, record)

            index = self._load_index()
            for idx_record in index["records"]:
                if idx_record["id"] == record_id:
                    idx_record["updated_at"] = now
                    if status:
                        idx_record["status"] = status
                    if thumbnail:
                        idx_record["thumbnail"] = thumbnail
                    if outline:
                        idx_record["page_count"] = len(outline.get("pages", []))
                    if images is not None and images.get("task_id"):
                        idx_record["task_id"] = images.get("task_id")
                    break

            self._save_index(index)
            return True

    def add_publish_record(
        self,
        record_id: str,
        account_id: str = "",
        account_name: str = "",
        account_alias: str = "",
        post_url: str = "",
        published_at: Optional[str] = None
    ) -> bool:
        """记录发布信息到历史记录（统一委托给当前存储适配器，支持 local/database/supabase）。"""
        return self.storage_adapter.add_publish_record(
            record_id,
            account_id=account_id,
            account_name=account_name,
            account_alias=account_alias,
            post_url=post_url,
            published_at=published_at,
        )

    def _add_publish_record_local(
        self,
        record_id: str,
        account_id: str = "",
        account_name: str = "",
        account_alias: str = "",
        post_url: str = "",
        published_at: Optional[str] = None
    ) -> bool:
        """本地模式：记录发布信息到历史记录（持锁 + 原子写）。"""
        now = published_at or datetime.now().isoformat()
        with locked_path(self.index_file):
            record = self._get_record_local(record_id)
            if not record:
                return False

            if "publish_info" not in record or not isinstance(record.get("publish_info"), dict):
                record["publish_info"] = {
                    "is_published": False,
                    "last_published_at": None,
                    "records": []
                }

            pub_list = record["publish_info"].setdefault("records", [])
            entry = {
                "account_id": str(account_id or ""),
                "account_name": str(account_name or "当前账号"),
                "account_alias": str(account_alias or ""),
                "post_url": str(post_url or ""),
                "published_at": now
            }
            pub_list.append(entry)
            record["publish_info"]["is_published"] = True
            record["publish_info"]["last_published_at"] = now

            record_path = self._get_record_path(record_id)
            atomic_write_json(record_path, record)

            index = self._load_index()
            display_label = str(account_alias or account_name or "小红书账号").strip()
            for r in index.get("records", []):
                if r.get("id") == record_id:
                    r["is_published"] = True
                    r["last_published_at"] = now
                    accs = r.get("published_accounts")
                    if not isinstance(accs, list):
                        accs = []
                    if display_label and display_label not in accs:
                        accs.append(display_label)
                    r["published_accounts"] = accs
                    if post_url:
                        r["post_url"] = str(post_url)
                    r["publish_info"] = record["publish_info"]
                    break

            self._save_index(index)
            return True

    def _add_publish_record_supabase(
        self,
        record_id: str,
        account_id: str = "",
        account_name: str = "",
        account_alias: str = "",
        post_url: str = "",
        published_at: Optional[str] = None
    ) -> bool:
        """Supabase 模式：记录发布信息到历史记录。"""
        from backend.utils.supabase_client import get_history_record as sb_get
        from backend.utils.supabase_client import update_history_record as sb_update

        now = published_at or datetime.now().isoformat()
        existing = sb_get(record_id)
        if not existing.get("success") or not existing.get("record"):
            return False

        raw_record = existing["record"]
        publish_info = raw_record.get("publish_info")
        if not isinstance(publish_info, dict):
            publish_info = {"is_published": False, "last_published_at": None, "records": []}
        records = publish_info.setdefault("records", [])
        records.append({
            "account_id": str(account_id or ""),
            "account_name": str(account_name or "当前账号"),
            "account_alias": str(account_alias or ""),
            "post_url": str(post_url or ""),
            "published_at": now,
        })
        publish_info["is_published"] = True
        publish_info["last_published_at"] = now

        res = sb_update(record_id, {"publish_info": publish_info})
        if res.get("success"):
            return True
        logger.warning(f"Supabase 更新 publish_info 失败（可能缺少 publish_info 列）: record_id={record_id}")
        return False

    def delete_record(self, record_id: str) -> bool:
        """
        删除历史记录

        会同时删除：
        1. 记录 JSON 文件（本地模式）/ 数据库记录（Supabase 模式）
        2. 关联的任务图片目录（本地模式）/ Storage 图片（Supabase 模式）
        3. 索引中的记录（本地模式）

        Args:
            record_id: 记录 ID

        Returns:
            bool: 删除是否成功，记录不存在时返回 False
        """
        return self.storage_adapter.delete_record(record_id)

    def _delete_record_supabase(self, record_id: str) -> bool:
        """Supabase 模式：删除历史记录"""
        from backend.utils.supabase_client import delete_history_record as sb_delete

        result = sb_delete(record_id)
        return result.get("success", False)

    def _delete_record_local(self, record_id: str) -> bool:
        """本地模式：删除历史记录（含路径安全校验，防止任意目录删除）。"""
        with locked_path(self.index_file):
            record = self._get_record_local(record_id)
            if not record:
                return False

            # 删除关联的任务图片目录（强制安全校验，防止 task_id 路径穿越删除历史根目录外目录）
            if record.get("images") and record["images"].get("task_id"):
                raw_task_id = str(record["images"]["task_id"])
                try:
                    safe_task_id = validate_safe_id(raw_task_id, "task_id")
                    base_dir = Path(self.history_dir).resolve()
                    task_dir_path = resolve_within(base_dir, safe_task_id)
                    if task_dir_path != base_dir and task_dir_path.exists() and task_dir_path.is_dir():
                        import shutil
                        shutil.rmtree(task_dir_path)
                        logger.info(f"已删除任务目录: {task_dir_path}")
                except ValueError as sec_err:
                    logger.warning(f"跳过非法 task_id 目录删除: task_id={raw_task_id}, err={sec_err}")
                except Exception as e:
                    logger.error(f"删除任务目录失败: task_id={raw_task_id}, {e}")

            record_path = self._get_record_path(record_id)
            try:
                os.remove(record_path)
            except Exception:
                return False

            index = self._load_index()
            index["records"] = [r for r in index["records"] if r["id"] != record_id]
            self._save_index(index)

            return True

    def list_records(
        self,
        page: int = 1,
        page_size: int = 20,
        status: Optional[str] = None
    ) -> Dict:
        """
        分页获取历史记录列表

        Args:
            page: 页码，从 1 开始
            page_size: 每页记录数
            status: 状态过滤（可选），支持：draft/generating/partial/completed/error

        Returns:
            Dict: 分页结果
                - records: 当前页的记录列表
                - total: 总记录数
                - page: 当前页码
                - page_size: 每页大小
                - total_pages: 总页数
        """
        return self.storage_adapter.list_records(page, page_size, status)

    def _list_records_supabase(self, page: int, page_size: int, status: Optional[str]) -> Dict:
        """Supabase 模式：获取历史记录列表"""
        from backend.utils.supabase_client import list_history_records as sb_list

        result = sb_list(page, page_size, status)
        if result.get("success"):
            total = result.get("total", 0)
            return {
                "records": result.get("records", []),
                "total": total,
                "page": page,
                "page_size": page_size,
                "total_pages": (total + page_size - 1) // page_size if total > 0 else 0
            }
        return {
            "records": [],
            "total": 0,
            "page": page,
            "page_size": page_size,
            "total_pages": 0
        }

    def _list_records_local(self, page: int, page_size: int, status: Optional[str]) -> Dict:
        """本地模式：获取历史记录列表"""
        index = self._load_index()
        records = index.get("records", [])

        # 按状态过滤
        if status:
            if status in {"published", "PUBLISHED"}:
                records = [
                    r for r in records
                    if r.get("is_published") or (isinstance(r.get("publish_info"), dict) and r["publish_info"].get("is_published"))
                ]
            elif status in {"pending_publish", "pending", "ready"}:
                records = [
                    r for r in records
                    if r.get("status") == "completed" and not (r.get("is_published") or (isinstance(r.get("publish_info"), dict) and r["publish_info"].get("is_published")))
                ]
            elif status in {"completed", "COMPLETED"}:
                records = [r for r in records if r.get("status") == "completed"]
            elif status in {"draft", "DRAFT"}:
                records = [r for r in records if r.get("status") in {"draft", "in_progress", "partial"}]
            elif status not in {"all", "ALL"}:
                records = [r for r in records if r.get("status") == status]

        # 默认按创建时间倒序排序（最新创建在前）
        records.sort(
            key=lambda r: (
                r.get("created_at") or r.get("updated_at") or "",
                r.get("updated_at") or "",
            ),
            reverse=True,
        )

        # 分页计算
        total = len(records)
        start = (page - 1) * page_size
        end = start + page_size
        page_records = records[start:end]

        return {
            "records": page_records,
            "total": total,
            "page": page,
            "page_size": page_size,
            "total_pages": (total + page_size - 1) // page_size
        }

    def search_records(self, keyword: str) -> List[Dict]:
        """
        根据关键词搜索历史记录

        Args:
            keyword: 搜索关键词（不区分大小写）

        Returns:
            List[Dict]: 匹配的记录列表（按创建时间倒序）
        """
        return self.storage_adapter.search_records(keyword)

    def _search_records_supabase(self, keyword: str) -> List[Dict]:
        """Supabase 模式：搜索历史记录"""
        from backend.utils.supabase_client import search_history_records as sb_search

        result = sb_search(keyword)
        if result.get("success"):
            return result.get("records", [])
        return []

    def _search_records_local(self, keyword: str) -> List[Dict]:
        """本地模式：搜索历史记录"""
        index = self._load_index()
        records = index.get("records", [])

        # 不区分大小写的标题搜索
        keyword_lower = keyword.lower()
        results = [
            r for r in records
            if keyword_lower in r.get("title", "").lower()
        ]

        return results

    def get_statistics(self) -> Dict:
        """
        获取历史记录统计信息

        Returns:
            Dict: 统计数据
                - total: 总记录数
                - by_status: 各状态的记录数
                    - draft: 草稿数
                    - generating: 生成中数
                    - partial: 部分完成数
                    - completed: 已完成数
                    - error: 错误数
        """
        return self.storage_adapter.get_statistics()

    def _get_statistics_supabase(self) -> Dict:
        """Supabase 模式：获取统计信息"""
        from backend.utils.supabase_client import get_history_statistics as sb_stats

        result = sb_stats()
        if result.get("success"):
            return result.get("statistics", {"total": 0, "by_status": {}})
        return {"total": 0, "by_status": {}}

    def _get_statistics_local(self) -> Dict:
        """本地模式：获取统计信息"""
        index = self._load_index()
        records = index.get("records", [])

        total = len(records)
        status_count = {}

        # 统计各状态的记录数
        for record in records:
            status = record.get("status", RecordStatus.DRAFT)
            status_count[status] = status_count.get(status, 0) + 1

        published = sum(
            1 for r in records
            if r.get("is_published") or (isinstance(r.get("publish_info"), dict) and r["publish_info"].get("is_published"))
        )
        pending = sum(
            1 for r in records
            if r.get("status") == "completed" and not (r.get("is_published") or (isinstance(r.get("publish_info"), dict) and r["publish_info"].get("is_published")))
        )
        status_count["published"] = published
        status_count["pending"] = pending

        return {
            "total": total,
            "by_status": status_count
        }

    def scan_and_sync_task_images(self, task_id: str) -> Dict[str, Any]:
        """
        扫描任务文件夹，同步图片列表

        根据实际生成的图片数量自动更新记录状态：
        - 无图片 -> draft（草稿）
        - 部分图片 -> partial（部分完成）
        - 全部图片 -> completed（已完成）

        Args:
            task_id: 任务 ID

        Returns:
            Dict[str, Any]: 扫描结果
                - success: 是否成功
                - record_id: 关联的记录 ID
                - task_id: 任务 ID
                - images_count: 图片数量
                - images: 图片文件名列表
                - status: 更新后的状态
                - error: 错误信息（失败时）
        """
        if self.storage_mode != STORAGE_MODE_LOCAL:
            return {
                "success": False,
                "error": "仅本地存储模式支持扫描任务目录同步图片"
            }

        safe_task_id = validate_safe_id(task_id, "task_id")
        task_dir = str(resolve_within(self.history_dir, safe_task_id))

        if not os.path.exists(task_dir) or not os.path.isdir(task_dir):
            return {
                "success": False,
                "error": f"任务目录不存在: {task_id}"
            }

        try:
            # 扫描目录下所有图片文件（排除缩略图）
            image_files = []
            for filename in os.listdir(task_dir):
                # 跳过缩略图文件（以 thumb_ 开头）
                if filename.startswith('thumb_'):
                    continue
                if filename.endswith('.png') or filename.endswith('.jpg') or filename.endswith('.jpeg'):
                    image_files.append(filename)

            # 按文件名排序（数字排序）
            def get_index(filename):
                try:
                    return int(filename.split('.')[0])
                except:
                    return 999

            image_files.sort(key=get_index)

            # 查找关联的历史记录
            index = self._load_index()
            record_id = None
            for rec in index.get("records", []):
                # 通过遍历所有记录，找到 task_id 匹配的记录
                record_detail = self.get_record(rec["id"])
                if record_detail and record_detail.get("images", {}).get("task_id") == task_id:
                    record_id = rec["id"]
                    break

            if record_id:
                # 更新历史记录
                record = self.get_record(record_id)
                if record:
                    # 根据生成图片数量判断状态
                    expected_count = len(record.get("outline", {}).get("pages", []))
                    actual_count = len(image_files)

                    if actual_count == 0:
                        status = RecordStatus.DRAFT  # 无图片：草稿
                    elif actual_count >= expected_count:
                        status = RecordStatus.COMPLETED  # 全部完成
                    else:
                        status = RecordStatus.PARTIAL  # 部分完成

                    # 更新图片列表和状态
                    self.update_record(
                        record_id,
                        images={
                            "task_id": task_id,
                            "generated": image_files
                        },
                        status=status,
                        thumbnail=image_files[0] if image_files else None
                    )

                    return {
                        "success": True,
                        "record_id": record_id,
                        "task_id": task_id,
                        "images_count": len(image_files),
                        "images": image_files,
                        "status": status
                    }

            # 没有关联的记录，返回扫描结果
            return {
                "success": True,
                "task_id": task_id,
                "images_count": len(image_files),
                "images": image_files,
                "no_record": True
            }

        except Exception as e:
            return {
                "success": False,
                "error": f"扫描任务失败: {str(e)}"
            }

    def scan_all_tasks(self) -> Dict[str, Any]:
        """
        扫描所有任务文件夹，同步图片列表

        批量扫描 history 目录下的所有任务文件夹，
        同步图片列表并更新记录状态。

        Returns:
            Dict[str, Any]: 扫描结果统计
                - success: 是否成功
                - total_tasks: 扫描的任务总数
                - synced: 成功同步的任务数
                - failed: 失败的任务数
                - orphan_tasks: 孤立任务列表（有图片但无记录）
                - results: 详细结果列表
                - error: 错误信息（失败时）
        """
        if self.storage_mode != STORAGE_MODE_LOCAL:
            return {
                "success": False,
                "error": "仅本地存储模式支持批量扫描任务目录"
            }

        if not os.path.exists(self.history_dir):
            return {
                "success": False,
                "error": "历史记录目录不存在"
            }

        try:
            synced_count = 0
            failed_count = 0
            orphan_tasks = []  # 没有关联记录的任务
            results = []

            # 遍历 history 目录
            for item in os.listdir(self.history_dir):
                item_path = os.path.join(self.history_dir, item)

                # 只处理目录（任务文件夹）
                if not os.path.isdir(item_path):
                    continue

                # 假设任务文件夹名就是 task_id
                task_id = item

                # 扫描并同步
                result = self.scan_and_sync_task_images(task_id)
                results.append(result)

                if result.get("success"):
                    if result.get("no_record"):
                        orphan_tasks.append(task_id)
                    else:
                        synced_count += 1
                else:
                    failed_count += 1

            return {
                "success": True,
                "total_tasks": len(results),
                "synced": synced_count,
                "failed": failed_count,
                "orphan_tasks": orphan_tasks,
                "results": results
            }

        except Exception as e:
            return {
                "success": False,
                "error": f"扫描所有任务失败: {str(e)}"
            }


_service_instance = None


def get_history_service() -> HistoryService:
    """
    获取历史记录服务实例（单例模式）

    Returns:
        HistoryService: 历史记录服务实例
    """
    global _service_instance
    if _service_instance is None:
        _service_instance = HistoryService()
    return _service_instance
