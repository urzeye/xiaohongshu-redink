"""异步图片任务应用层服务。"""

from __future__ import annotations

import base64
import inspect
import logging
import os
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from backend.domain.ports import ImageJobRepositoryPort
from backend.infrastructure.persistence import get_image_job_repository

from .image_generation_application_service import (
    ImageGenerationApplicationService,
    get_image_generation_application_service,
)

logger = logging.getLogger(__name__)
_image_job_application_service: "ImageJobApplicationService | None" = None


def _parse_base64_images(images_base64: Any) -> List[bytes]:
    """解析 base64 图片字符串列表。"""
    if not isinstance(images_base64, list):
        return []
    result: List[bytes] = []
    for item in images_base64:
        if not isinstance(item, str):
            continue
        encoded = item.split(",", 1)[1] if "," in item else item
        try:
            result.append(base64.b64decode(encoded))
        except Exception:
            continue
    return result


class ImageJobApplicationService:
    """负责图片任务的创建、执行、查询与取消。"""

    def __init__(
        self,
        image_generation_service: ImageGenerationApplicationService,
        repository: ImageJobRepositoryPort,
    ) -> None:
        self._image_generation_service = image_generation_service
        self._repository = repository
        max_workers = max(1, int(os.getenv("IMAGE_JOB_MAX_WORKERS", "2")))
        self._executor = ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="image-job")
        self._futures: Dict[str, Any] = {}
        self._lock = threading.Lock()

    def create_job(
        self,
        *,
        pages: List[Dict[str, Any]],
        task_id: Optional[str] = None,
        record_id: Optional[str] = None,
        full_outline: str = "",
        user_images_base64: Optional[List[str]] = None,
        user_topic: str = "",
        user_prompt: str = "",
        system_prompt: str = "",
    ) -> str:
        """创建异步任务并启动后台执行（未传 task_id 时提前生成，确保每页完成与收尾都能同步历史）。"""
        normalized_task_id = (
            (task_id or "").strip() if isinstance(task_id, str) or task_id is None else str(task_id).strip()
        )
        if not normalized_task_id:
            normalized_task_id = f"task_{uuid.uuid4().hex[:8]}"
        normalized_record_id = (
            (record_id or "").strip() if isinstance(record_id, str) or record_id is None else str(record_id).strip()
        )
        payload = {
            "pages": pages,
            "task_id": normalized_task_id,
            "record_id": normalized_record_id or None,
            "full_outline": full_outline,
            "user_images": user_images_base64 or [],
            "user_topic": user_topic,
            "user_prompt": user_prompt,
            "system_prompt": system_prompt,
        }
        job_id = self._repository.create_job(payload, status="queued")
        self._repository.update_job(job_id, {"task_id": normalized_task_id})
        for page in pages:
            index = int(page.get("index", -1))
            if index >= 0:
                self._repository.upsert_job_item(job_id, index, {"status": "queued"})

        with self._lock:
            self._futures[job_id] = self._executor.submit(self._run_job, job_id)
        return job_id

    @staticmethod
    def _sync_history_record(
        record_id: Optional[str],
        task_id: Optional[str],
        pages: List[Dict[str, Any]],
        generated_images: Dict[int, str],
        completed_count: int,
        failed_count: int = 0,
        finished: bool = False,
    ) -> None:
        """同步异步任务产出到历史记录（失败时打日志而不是静默吞掉）。"""
        if not record_id or not task_id:
            return
        try:
            from backend.application.services import get_history_application_service

            history_app_service = get_history_application_service()
            gen_list = [
                generated_images.get(p_idx, "").split("/")[-1].split("?")[0]
                for p_idx in range(len(pages))
            ]
            thumb_name = next((name for name in gen_list if name), None)
            if completed_count >= len(pages) and failed_count == 0:
                record_status = "completed"
            elif finished and completed_count == 0:
                record_status = "error"
            else:
                record_status = "partial"
            history_app_service.update_record(
                record_id,
                images={"task_id": task_id, "generated": gen_list},
                status=record_status,
                thumbnail=f"thumb_{thumb_name}" if thumb_name else None,
            )
        except Exception as exc:
            logger.warning(f"异步图片任务同步历史记录失败: record_id={record_id}, task_id={task_id}, error={exc}")

    def get_job(self, job_id: str) -> Optional[Dict[str, Any]]:
        """获取任务详情。"""
        return self._repository.get_job(job_id)

    def list_jobs(self, page: int = 1, page_size: int = 20, status: Optional[str] = None) -> Dict[str, Any]:
        """分页查询任务列表。"""
        return self._repository.list_jobs(page=page, page_size=page_size, status=status)

    def cancel_job(self, job_id: str) -> bool:
        """请求取消任务。"""
        return self._repository.mark_cancel_requested(job_id)

    def _run_job(self, job_id: str) -> None:
        """后台执行任务。"""
        job = self._repository.get_job(job_id)
        if not job:
            return

        payload = job.get("payload", {})
        pages = payload.get("pages", [])
        if not isinstance(pages, list) or not pages:
            self._repository.update_job(
                job_id,
                {
                    "status": "failed",
                    "error": "任务参数错误：pages 不能为空",
                    "finished_at": datetime.now(timezone.utc),
                },
            )
            return

        task_id = payload.get("task_id")
        if isinstance(task_id, str):
            task_id = task_id.strip() or None
        record_id = payload.get("record_id")
        if isinstance(record_id, str):
            record_id = record_id.strip() or None
        full_outline = str(payload.get("full_outline") or "")
        user_topic = str(payload.get("user_topic") or "")
        user_prompt = str(payload.get("user_prompt") or "")
        system_prompt = str(payload.get("system_prompt") or "")
        user_images = _parse_base64_images(payload.get("user_images"))

        self._repository.update_job(
            job_id,
            {
                "status": "running",
                "started_at": datetime.now(timezone.utc),
                "total_pages": len(pages),
                "completed_pages": 0,
                "failed_pages": 0,
                "error": None,
            },
        )

        generated_images: Dict[int, str] = {}
        completed_count = 0
        failed_count = 0
        final_task_id = task_id or f"task_{uuid.uuid4().hex[:8]}"

        def _is_cancel_requested() -> bool:
            latest = self._repository.get_job(job_id)
            return bool(latest and latest.get("cancel_requested"))

        try:
            gen_kwargs: Dict[str, Any] = {
                "pages": pages,
                "task_id": final_task_id,
                "full_outline": full_outline,
                "user_images": user_images if user_images else None,
                "user_topic": user_topic,
                "user_prompt": user_prompt,
                "system_prompt": system_prompt,
            }
            # 仅当目标实现支持 cancel_check 或 **kwargs 时传入，兼容测试替身签名
            try:
                sig = inspect.signature(self._image_generation_service.generate_images)
                if "cancel_check" in sig.parameters or any(
                    p.kind == inspect.Parameter.VAR_KEYWORD for p in sig.parameters.values()
                ):
                    gen_kwargs["cancel_check"] = _is_cancel_requested
            except Exception:
                pass

            for event in self._image_generation_service.generate_images(**gen_kwargs):
                if _is_cancel_requested():
                    self._sync_history_record(
                        record_id, final_task_id, pages, generated_images, completed_count, failed_count, finished=True
                    )
                    self._repository.update_job(
                        job_id,
                        {
                            "status": "cancelled",
                            "task_id": final_task_id,
                            "finished_at": datetime.now(timezone.utc),
                            "result": {
                                "task_id": final_task_id,
                                "images": generated_images,
                                "completed": completed_count,
                                "failed": failed_count,
                            },
                        },
                    )
                    return

                event_type = str(event.get("event") or "")
                event_data = event.get("data") if isinstance(event.get("data"), dict) else {}
                if event_type == "complete":
                    idx = int(event_data.get("index", -1))
                    image_url = str(event_data.get("image_url") or "")
                    if idx >= 0 and image_url:
                        generated_images[idx] = image_url
                        completed_count += 1
                        self._repository.upsert_job_item(
                            job_id,
                            idx,
                            {"status": "success", "image_url": image_url, "error": None},
                        )
                        self._repository.update_job(
                            job_id,
                            {"completed_pages": completed_count, "failed_pages": failed_count, "task_id": final_task_id},
                        )
                        self._sync_history_record(
                            record_id, final_task_id, pages, generated_images, completed_count, failed_count
                        )
                elif event_type == "error":
                    idx = int(event_data.get("index", -1))
                    message = str(event_data.get("message") or "生成失败")
                    if idx >= 0:
                        failed_count += 1
                        self._repository.upsert_job_item(
                            job_id,
                            idx,
                            {"status": "failed", "error": message},
                        )
                        self._repository.update_job(
                            job_id,
                            {"completed_pages": completed_count, "failed_pages": failed_count},
                        )
                elif event_type == "finish":
                    final_task_id = event_data.get("task_id") or final_task_id
                    self._sync_history_record(
                        record_id, final_task_id, pages, generated_images, completed_count, failed_count, finished=True
                    )

            # 若因 cancel_check 提前结束生成器，记录为 cancelled
            if _is_cancel_requested():
                self._sync_history_record(
                    record_id, final_task_id, pages, generated_images, completed_count, failed_count, finished=True
                )
                self._repository.update_job(
                    job_id,
                    {
                        "status": "cancelled",
                        "task_id": final_task_id,
                        "finished_at": datetime.now(timezone.utc),
                        "result": {
                            "task_id": final_task_id,
                            "images": generated_images,
                            "completed": completed_count,
                            "failed": failed_count,
                        },
                    },
                )
                return

            # 收尾兜底补写一次最终历史记录状态
            self._sync_history_record(
                record_id, final_task_id, pages, generated_images, completed_count, failed_count, finished=True
            )
            final_status = "success" if failed_count == 0 else "failed"
            self._repository.update_job(
                job_id,
                {
                    "status": final_status,
                    "task_id": final_task_id,
                    "finished_at": datetime.now(timezone.utc),
                    "result": {
                        "task_id": final_task_id,
                        "images": generated_images,
                        "completed": completed_count,
                        "failed": failed_count,
                    },
                },
            )
        except Exception as exc:
            self._repository.update_job(
                job_id,
                {
                    "status": "failed",
                    "error": str(exc),
                    "finished_at": datetime.now(timezone.utc),
                    "result": {
                        "task_id": final_task_id,
                        "images": generated_images,
                        "completed": completed_count,
                        "failed": failed_count,
                    },
                },
            )
        finally:
            with self._lock:
                self._futures.pop(job_id, None)


def get_image_job_application_service() -> ImageJobApplicationService:
    """获取异步图片任务应用层服务单例。"""
    global _image_job_application_service
    if _image_job_application_service is None:
        _image_job_application_service = ImageJobApplicationService(
            image_generation_service=get_image_generation_application_service(),
            repository=get_image_job_repository(),
        )
    return _image_job_application_service
