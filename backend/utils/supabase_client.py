"""
Supabase 客户端

用于与 Supabase 数据库交互，存储发布记录与历史记录等数据。
当未安装 supabase-py 时自动使用 REST 回退客户端（与 supabase-py 保持一致的 `.execute()` 与 `.data` 接口）。
"""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from urllib.parse import quote

import requests

logger = logging.getLogger(__name__)

# 模块级默认值仅作兼容导出；运行时始终优先动态读取环境变量
SUPABASE_URL = os.getenv("SUPABASE_URL", "")
SUPABASE_KEY = os.getenv("SUPABASE_KEY", "")
DEFAULT_TIMEOUT_SECONDS = 30

_supabase_client: Any = None
_supabase_client_creds: tuple[str, str] | None = None


def _get_supabase_credentials() -> tuple[str, str]:
    """动态读取当前有效的 Supabase 凭据（支持配置热重载与测试隔离）。"""
    url = (os.getenv("SUPABASE_URL") or SUPABASE_URL or "").strip().rstrip("/")
    key = (os.getenv("SUPABASE_KEY") or SUPABASE_KEY or "").strip()
    return url, key


@dataclass
class SupabaseResponse:
    """与 supabase-py 对齐的响应对象（支持 .data / .error 属性访问）。"""

    data: Any
    error: Any = None


def get_supabase_client():
    """获取 Supabase 客户端实例（环境变量变化时自动重建）。"""
    global _supabase_client, _supabase_client_creds
    url, key = _get_supabase_credentials()
    creds = (url, key)
    if _supabase_client is not None and _supabase_client_creds == creds:
        return _supabase_client

    try:
        from supabase import create_client

        _supabase_client = create_client(url, key)
        logger.info("Supabase 客户端初始化成功")
    except ImportError:
        logger.warning("supabase-py 未安装，使用 REST API 回退模式")
        _supabase_client = SupabaseRestClient(url, key)
    except Exception as e:
        logger.error(f"Supabase 客户端初始化失败，回退 REST API 模式: {e}")
        _supabase_client = SupabaseRestClient(url, key)

    _supabase_client_creds = creds
    return _supabase_client


class SupabaseRestClient:
    """使用 REST API 的 Supabase 客户端（与 supabase-py 链式调用及返回结构一致）。"""

    def __init__(self, url: str, key: str, timeout: int = DEFAULT_TIMEOUT_SECONDS):
        self.url = (url or "").rstrip("/")
        self.key = (key or "").strip()
        self.timeout = timeout
        self.headers = {
            "apikey": self.key,
            "Authorization": f"Bearer {self.key}",
            "Content-Type": "application/json",
            "Prefer": "return=representation",
        }

    def table(self, name: str) -> SupabaseTable:
        return SupabaseTable(self, name)


class SupabaseTable:
    """Supabase 表操作类。"""

    def __init__(self, client: SupabaseRestClient, table_name: str):
        self.client = client
        self.table_name = quote(str(table_name), safe="")
        self.base_url = f"{client.url}/rest/v1/{self.table_name}"

    def insert(self, data: Any) -> SupabaseQuery:
        """构造插入查询对象，调用 .execute() 执行并返回 SupabaseResponse。"""
        return SupabaseQuery(self, "*", "POST", data)

    def select(self, columns: str = "*") -> SupabaseQuery:
        """构造查询对象。"""
        return SupabaseQuery(self, columns, "GET")

    def update(self, data: Dict[str, Any]) -> SupabaseQuery:
        """构造更新查询对象。"""
        return SupabaseQuery(self, "*", "PATCH", data)

    def delete(self) -> SupabaseQuery:
        """构造删除查询对象。"""
        return SupabaseQuery(self, "*", "DELETE")


class SupabaseQuery:
    """Supabase 查询构建器（所有过滤值均做 URL 编码，避免 PostgREST 注入）。"""

    def __init__(self, table: SupabaseTable, columns: str = "*", method: str = "GET", data: Any = None):
        self.table = table
        self.columns = columns
        self.method = method
        self.data = data
        self.filters: List[str] = []
        self._order: Optional[str] = None
        self._limit: Optional[int] = None

    def eq(self, column: str, value: Any) -> SupabaseQuery:
        """等于条件（对列名与值进行 URL 编码）。"""
        encoded_col = quote(str(column), safe="")
        encoded_val = quote(str(value), safe="")
        self.filters.append(f"{encoded_col}=eq.{encoded_val}")
        return self

    def order(self, column: str, desc: bool = False) -> SupabaseQuery:
        """排序。"""
        encoded_col = quote(str(column), safe="")
        self._order = f"{encoded_col}.{'desc' if desc else 'asc'}"
        return self

    def limit(self, count: int) -> SupabaseQuery:
        """限制返回数量。"""
        self._limit = max(0, int(count))
        return self

    def execute(self) -> SupabaseResponse:
        """执行 HTTP 请求并返回带 .data 属性的 SupabaseResponse 对象。"""
        timeout = self.table.client.timeout
        headers = self.table.client.headers

        if self.method == "POST":
            response = requests.post(
                self.table.base_url,
                headers=headers,
                json=self.data,
                timeout=timeout,
            )
            response.raise_for_status()
            payload = response.json() if response.content else []
            data_list = payload if isinstance(payload, list) else ([payload] if payload else [])
            return SupabaseResponse(data=data_list, error=None)

        encoded_cols = quote(str(self.columns), safe="*,()")
        url = f"{self.table.base_url}?select={encoded_cols}"
        if self.filters:
            url += "&" + "&".join(self.filters)
        if self._order:
            url += f"&order={self._order}"
        if self._limit is not None:
            url += f"&limit={self._limit}"

        if self.method == "GET":
            response = requests.get(url, headers=headers, timeout=timeout)
        elif self.method == "PATCH":
            response = requests.patch(url, headers=headers, json=self.data, timeout=timeout)
        elif self.method == "DELETE":
            response = requests.delete(url, headers=headers, timeout=timeout)
        else:
            raise ValueError(f"不支持的方法: {self.method}")

        response.raise_for_status()
        payload = response.json() if response.content else []
        return SupabaseResponse(data=payload, error=None)


# ==================== 发布记录操作 ====================


def create_publish_record(
    title: str,
    content: str,
    tags: List[str],
    images: List[Dict[str, Any]],
    project_id: Optional[str] = None,
) -> Dict[str, Any]:
    """创建发布记录"""
    client = get_supabase_client()

    data = {
        "title": title,
        "content": content,
        "tags": tags,
        "images": images,
        "status": "draft",
        "project_id": project_id,
    }

    try:
        result = client.table("xiaohongshu_posts").insert(data).execute()
        record = result.data[0] if result.data else {}
        logger.info(f"创建发布记录成功: {record.get('id', 'unknown')}")
        return {"success": True, "record": record}
    except Exception as e:
        logger.error(f"创建发布记录失败: {e}")
        return {"success": False, "error": str(e)}


def update_publish_status(
    record_id: str,
    status: str,
    post_url: Optional[str] = None,
    error: Optional[str] = None,
) -> Dict[str, Any]:
    """更新发布状态"""
    client = get_supabase_client()

    data: Dict[str, Any] = {"status": status}
    if post_url:
        data["post_url"] = post_url
        data["published_at"] = datetime.now(timezone.utc).isoformat()
    if error:
        data["error"] = error

    try:
        result = client.table("xiaohongshu_posts").update(data).eq("id", record_id).execute()
        logger.info(f"更新发布状态成功: {record_id} -> {status}")
        return {"success": True, "record": result.data if result.data else []}
    except Exception as e:
        logger.error(f"更新发布状态失败: {e}")
        return {"success": False, "error": str(e)}


def get_publish_records(
    status: Optional[str] = None,
    limit: int = 20,
) -> Dict[str, Any]:
    """获取发布记录列表"""
    client = get_supabase_client()

    try:
        query = client.table("xiaohongshu_posts").select("*")
        if status:
            query = query.eq("status", status)
        query = query.order("created_at", desc=True).limit(limit)

        result = query.execute()
        return {"success": True, "records": result.data if result.data else []}
    except Exception as e:
        logger.error(f"获取发布记录失败: {e}")
        return {"success": False, "error": str(e), "records": []}


def get_publish_record(record_id: str) -> Dict[str, Any]:
    """获取单条发布记录"""
    client = get_supabase_client()

    try:
        result = client.table("xiaohongshu_posts").select("*").eq("id", record_id).execute()
        records = result.data if result.data else []
        if records:
            return {"success": True, "record": records[0]}
        return {"success": False, "error": "记录不存在"}
    except Exception as e:
        logger.error(f"获取发布记录失败: {e}")
        return {"success": False, "error": str(e)}


# ==================== Storage 操作 ====================

STORAGE_BUCKET = "renderink-images"


def upload_image(task_id: str, filename: str, data: bytes, content_type: str = "image/png") -> Optional[str]:
    """上传图片到 Supabase Storage。"""
    supabase_url, supabase_key = _get_supabase_credentials()
    safe_task = quote(str(task_id), safe="")
    safe_file = quote(str(filename), safe="")
    path = f"{safe_task}/{safe_file}"
    url = f"{supabase_url}/storage/v1/object/{STORAGE_BUCKET}/{path}"

    headers = {
        "apikey": supabase_key,
        "Authorization": f"Bearer {supabase_key}",
        "Content-Type": content_type,
        "x-upsert": "true",
    }

    try:
        response = requests.post(url, headers=headers, data=data, timeout=60)
        response.raise_for_status()
        public_url = get_image_url(task_id, filename)
        logger.debug(f"图片上传成功: {path}")
        return public_url
    except Exception as e:
        logger.error(f"图片上传失败: {path}, 错误: {e}")
        return None


def delete_image(task_id: str, filename: str) -> bool:
    """从 Supabase Storage 删除图片。"""
    supabase_url, supabase_key = _get_supabase_credentials()
    safe_task = quote(str(task_id), safe="")
    safe_file = quote(str(filename), safe="")
    path = f"{safe_task}/{safe_file}"
    url = f"{supabase_url}/storage/v1/object/{STORAGE_BUCKET}/{path}"

    headers = {
        "apikey": supabase_key,
        "Authorization": f"Bearer {supabase_key}",
    }

    try:
        response = requests.delete(url, headers=headers, timeout=DEFAULT_TIMEOUT_SECONDS)
        response.raise_for_status()
        logger.debug(f"图片删除成功: {path}")
        return True
    except Exception as e:
        logger.error(f"图片删除失败: {path}, 错误: {e}")
        return False


def delete_task_images(task_id: str) -> bool:
    """删除任务下的所有图片。"""
    supabase_url, supabase_key = _get_supabase_credentials()
    list_url = f"{supabase_url}/storage/v1/object/list/{STORAGE_BUCKET}"

    headers = {
        "apikey": supabase_key,
        "Authorization": f"Bearer {supabase_key}",
        "Content-Type": "application/json",
    }

    try:
        response = requests.post(
            list_url,
            headers=headers,
            json={"prefix": f"{task_id}/"},
            timeout=DEFAULT_TIMEOUT_SECONDS,
        )
        response.raise_for_status()
        files = response.json()

        if files:
            paths = [f"{task_id}/{f['name']}" for f in files]
            delete_url = f"{supabase_url}/storage/v1/object/{STORAGE_BUCKET}"
            response = requests.delete(
                delete_url,
                headers=headers,
                json={"prefixes": paths},
                timeout=DEFAULT_TIMEOUT_SECONDS,
            )
            response.raise_for_status()

        logger.info(f"删除任务图片成功: {task_id}, 共 {len(files)} 个文件")
        return True
    except Exception as e:
        logger.error(f"删除任务图片失败: {task_id}, 错误: {e}")
        return False


def get_image_url(task_id: str, filename: str) -> str:
    """获取图片的公开 URL。"""
    supabase_url, _ = _get_supabase_credentials()
    safe_task = quote(str(task_id), safe="")
    safe_file = quote(str(filename), safe="")
    return f"{supabase_url}/storage/v1/object/public/{STORAGE_BUCKET}/{safe_task}/{safe_file}"


# ==================== 历史记录操作 ====================


def create_history_record(
    title: str,
    topic: Optional[str] = None,
    task_id: Optional[str] = None,
    outline: Optional[Dict] = None,
    images: Optional[List[str]] = None,
    thumbnail: Optional[str] = None,
    status: str = "draft",
    page_count: int = 0,
) -> Dict[str, Any]:
    """创建历史记录"""
    client = get_supabase_client()

    data = {
        "title": title,
        "topic": topic,
        "task_id": task_id,
        "outline": outline or {},
        "images": images or [],
        "thumbnail": thumbnail,
        "status": status,
        "page_count": page_count,
    }

    try:
        result = client.table("history_records").insert(data).execute()
        record = result.data[0] if result.data else {}
        logger.info(f"创建历史记录成功: {record.get('id', 'unknown')}")
        return {"success": True, "record": record}
    except Exception as e:
        logger.error(f"创建历史记录失败: {e}")
        return {"success": False, "error": str(e)}


def get_history_record(record_id: str) -> Dict[str, Any]:
    """获取单条历史记录"""
    client = get_supabase_client()

    try:
        result = client.table("history_records").select("*").eq("id", record_id).execute()
        records = result.data if result.data else []
        if records:
            return {"success": True, "record": records[0]}
        return {"success": False, "error": "记录不存在"}
    except Exception as e:
        logger.error(f"获取历史记录失败: {e}")
        return {"success": False, "error": str(e)}


def get_history_record_by_task_id(task_id: str) -> Dict[str, Any]:
    """通过任务 ID 获取历史记录"""
    client = get_supabase_client()

    try:
        result = client.table("history_records").select("*").eq("task_id", task_id).execute()
        records = result.data if result.data else []
        if records:
            return {"success": True, "record": records[0]}
        return {"success": False, "error": "记录不存在"}
    except Exception as e:
        logger.error(f"获取历史记录失败: {e}")
        return {"success": False, "error": str(e)}


def update_history_record(record_id: str, data: Dict[str, Any]) -> Dict[str, Any]:
    """更新历史记录"""
    client = get_supabase_client()

    try:
        result = client.table("history_records").update(data).eq("id", record_id).execute()
        records = result.data if result.data else []
        if records:
            logger.info(f"更新历史记录成功: {record_id}")
            return {"success": True, "record": records[0]}
        return {"success": False, "error": "记录不存在或更新失败"}
    except Exception as e:
        logger.error(f"更新历史记录失败: {e}")
        return {"success": False, "error": str(e)}


def delete_history_record(record_id: str) -> Dict[str, Any]:
    """删除历史记录"""
    client = get_supabase_client()

    try:
        record_result = get_history_record(record_id)
        if record_result.get("success") and record_result.get("record"):
            task_id = record_result["record"].get("task_id")
            if task_id:
                delete_task_images(task_id)

        client.table("history_records").delete().eq("id", record_id).execute()
        logger.info(f"删除历史记录成功: {record_id}")
        return {"success": True}
    except Exception as e:
        logger.error(f"删除历史记录失败: {e}")
        return {"success": False, "error": str(e)}


def list_history_records(
    page: int = 1,
    page_size: int = 20,
    status: Optional[str] = None,
) -> Dict[str, Any]:
    """获取历史记录列表"""
    supabase_url, supabase_key = _get_supabase_credentials()
    offset = max(0, (int(page) - 1) * int(page_size))

    url = f"{supabase_url}/rest/v1/history_records?select=*"
    if status:
        url += f"&status=eq.{quote(str(status), safe='')}"
    url += f"&order=created_at.desc&offset={offset}&limit={int(page_size)}"

    headers = {
        "apikey": supabase_key,
        "Authorization": f"Bearer {supabase_key}",
        "Prefer": "count=exact",
    }

    try:
        response = requests.get(url, headers=headers, timeout=DEFAULT_TIMEOUT_SECONDS)
        response.raise_for_status()
        records = response.json()

        content_range = response.headers.get("Content-Range", "")
        total = 0
        if "/" in content_range:
            total_str = content_range.split("/")[-1]
            if total_str != "*":
                total = int(total_str)

        return {
            "success": True,
            "records": records,
            "total": total,
            "page": page,
            "page_size": page_size,
        }
    except Exception as e:
        logger.error(f"获取历史记录列表失败: {e}")
        return {"success": False, "error": str(e), "records": [], "total": 0}


def search_history_records(keyword: str, limit: int = 20) -> Dict[str, Any]:
    """搜索历史记录（对 keyword 进行 URL 编码防止 PostgREST 查询注入）。"""
    supabase_url, supabase_key = _get_supabase_credentials()
    encoded_keyword = quote(str(keyword or ""), safe="")
    url = (
        f"{supabase_url}/rest/v1/history_records"
        f"?select=*&title=ilike.*{encoded_keyword}*&order=created_at.desc&limit={int(limit)}"
    )

    headers = {
        "apikey": supabase_key,
        "Authorization": f"Bearer {supabase_key}",
    }

    try:
        response = requests.get(url, headers=headers, timeout=DEFAULT_TIMEOUT_SECONDS)
        response.raise_for_status()
        records = response.json()
        return {"success": True, "records": records}
    except Exception as e:
        logger.error(f"搜索历史记录失败: {e}")
        return {"success": False, "error": str(e), "records": []}


def get_history_statistics() -> Dict[str, Any]:
    """获取历史记录统计信息"""
    supabase_url, supabase_key = _get_supabase_credentials()
    headers = {
        "apikey": supabase_key,
        "Authorization": f"Bearer {supabase_key}",
    }

    try:
        total_url = f"{supabase_url}/rest/v1/history_records?select=id"
        response = requests.get(
            total_url,
            headers={**headers, "Prefer": "count=exact"},
            timeout=DEFAULT_TIMEOUT_SECONDS,
        )
        response.raise_for_status()
        content_range = response.headers.get("Content-Range", "0-0/0")
        total = int(content_range.split("/")[-1]) if "/" in content_range else 0

        stats: Dict[str, Any] = {"total": total, "by_status": {}}

        for status in ["draft", "generating", "partial", "completed", "error"]:
            status_url = f"{supabase_url}/rest/v1/history_records?select=id&status=eq.{quote(status, safe='')}"
            response = requests.get(
                status_url,
                headers={**headers, "Prefer": "count=exact"},
                timeout=DEFAULT_TIMEOUT_SECONDS,
            )
            response.raise_for_status()
            content_range = response.headers.get("Content-Range", "0-0/0")
            count = int(content_range.split("/")[-1]) if "/" in content_range else 0
            stats["by_status"][status] = count

        return {"success": True, "statistics": stats}
    except Exception as e:
        logger.error(f"获取统计信息失败: {e}")
        return {"success": False, "error": str(e)}
