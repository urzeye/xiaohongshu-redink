"""图片生成服务"""
import logging
import os
import base64
import uuid
import time
import threading
import hashlib
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor, as_completed, TimeoutError
from typing import Any, Callable, Dict, Generator, List, Optional, Tuple
from backend.application.services.provider_config_service import get_provider_config_service
from backend.infrastructure.generators.factory import ImageGeneratorFactory
from backend.utils.image_compressor import compress_image
from backend.utils.path_safety import resolve_within, validate_safe_id

logger = logging.getLogger(__name__)

# 存储模式常量
STORAGE_MODE_LOCAL = "local"
STORAGE_MODE_SUPABASE = "supabase"


class ImageService:
    """图片生成服务类"""

    # 并发配置
    MAX_CONCURRENT = max(1, int(os.getenv('GEMINI_MAX_CONCURRENT', '1')))  # 默认保持 1，允许环境变量覆盖
    AUTO_RETRY_COUNT = max(0, int(os.getenv('IMAGE_RETRY_COUNT', '1')))  # 默认 1，允许环境变量覆盖
    REQUEST_DELAY = max(0, int(os.getenv('IMAGE_REQUEST_DELAY', '35')))  # 请求间隔（秒），支持环境变量覆盖
    MAX_TASK_STATES = 50  # 任务状态内存缓存上限，超限按 FIFO 淘汰防止内存泄漏

    def __init__(self, provider_name: str = None):
        """
        初始化图片生成服务

        Args:
            provider_name: 服务商名称，如果为None则使用配置文件中的激活服务商
        """
        logger.debug("初始化 ImageService...")
        self.provider_config_service = get_provider_config_service()

        # 存储模式（默认为本地）
        self.storage_mode = os.getenv("HISTORY_STORAGE_MODE", STORAGE_MODE_LOCAL)
        logger.info(f"图片存储模式: {self.storage_mode}")

        # 获取服务商配置
        if provider_name is None:
            provider_name = self.provider_config_service.get_active_image_provider()

        logger.info(f"使用图片服务商: {provider_name}")
        provider_config = {}
        try:
            provider_config = self.provider_config_service.resolve_image_provider_config(provider_name=provider_name)
        except Exception as e:
            logger.warning(f"ImageService 暂未配置有效服务商: {e}")

        # 创建生成器实例（先初始化默认 provider_type 防止无有效 Key 时抛 UnboundLocalError）
        self.generator = None
        provider_type = "unconfigured"
        if provider_config:
            provider_type = provider_config.get('type', provider_name)
            logger.debug(f"创建生成器: type={provider_type}")
            try:
                self.generator = ImageGeneratorFactory.create(provider_type, provider_config)
            except Exception as e:
                logger.warning(f"创建图片生成器失败: {e}")

        # 保存配置信息
        self.provider_name = provider_name
        self.provider_config = provider_config

        # 检查是否启用短 prompt 模式
        self.use_short_prompt = provider_config.get('short_prompt', False)

        # 加载提示词模板
        self.prompt_template = self._load_prompt_template()
        self.prompt_template_short = self._load_prompt_template(short=True)

        # 历史记录根目录（本地模式使用，优先读取 REDINK_DATA_DIR 解耦目录）
        data_dir_env = os.getenv("REDINK_DATA_DIR")
        if data_dir_env:
            self.history_root_dir = os.path.join(data_dir_env, "history")
        else:
            self.history_root_dir = os.path.join(
                os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__)))),
                "history"
            )
        if self.storage_mode == STORAGE_MODE_LOCAL:
            os.makedirs(self.history_root_dir, exist_ok=True)

        # 任务状态内存缓存（加锁 + 有界 LRU/FIFO 淘汰，避免多任务并发竞争与内存泄漏）
        self._task_states_lock = threading.RLock()
        self._task_states: "OrderedDict[str, Dict[str, Any]]" = OrderedDict()

        logger.info(f"ImageService 初始化完成: provider={provider_name}, type={provider_type}")

    def _resolve_task_dir(self, task_id: str) -> str:
        """经安全校验解析本地模式任务输出目录。"""
        safe_task_id = validate_safe_id(task_id, "task_id")
        return str(resolve_within(self.history_root_dir, safe_task_id))

    def _set_task_state(self, task_id: str, state: Dict[str, Any]) -> None:
        """线程安全写入任务状态并按上限淘汰最旧条目。"""
        with self._task_states_lock:
            if task_id in self._task_states:
                self._task_states.move_to_end(task_id)
            self._task_states[task_id] = state
            while len(self._task_states) > self.MAX_TASK_STATES:
                self._task_states.popitem(last=False)

    def _record_task_success(self, task_id: str, index: int, filename: str, cover_image: Optional[bytes] = None) -> None:
        with self._task_states_lock:
            state = self._task_states.get(task_id)
            if state is None:
                return
            state["generated"][index] = filename
            state["failed"].pop(index, None)
            if cover_image is not None:
                state["cover_image"] = cover_image

    def _record_task_failure(self, task_id: str, index: int, error: Optional[str]) -> None:
        with self._task_states_lock:
            state = self._task_states.get(task_id)
            if state is None:
                return
            state["failed"][index] = error

    @staticmethod
    def _sleep_interruptible(seconds: float, cancel_check: Optional[Callable[[], bool]] = None) -> bool:
        """可被取消信号中断的等待；若被取消返回 True，否则等待结束返回 False。"""
        deadline = time.monotonic() + max(0.0, float(seconds))
        while True:
            if cancel_check is not None:
                try:
                    if cancel_check():
                        return True
                except Exception:
                    pass
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return False
            time.sleep(min(0.5, remaining))

    @property
    def is_supabase_mode(self) -> bool:
        """是否使用 Supabase 存储模式"""
        return self.storage_mode == STORAGE_MODE_SUPABASE

    def _load_prompt_template(self, short: bool = False) -> str:
        """加载 Prompt 模板"""
        filename = "image_prompt_short.txt" if short else "image_prompt.txt"
        prompt_path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
            "prompts",
            filename
        )
        if not os.path.exists(prompt_path):
            # 如果短模板不存在，返回空字符串
            return ""
        with open(prompt_path, "r", encoding="utf-8") as f:
            return f.read()

    def _save_image(self, image_data: bytes, filename: str, task_id: str, task_dir: Optional[str] = None) -> str:
        """
        保存图片，同时生成缩略图（所有任务上下文均经参数显式透传，杜绝并发串写）。
        """
        if self.is_supabase_mode:
            return self._save_image_supabase(image_data, filename, task_id)
        resolved_dir = task_dir or self._resolve_task_dir(task_id)
        return self._save_image_local(image_data, filename, resolved_dir)

    def _save_image_supabase(self, image_data: bytes, filename: str, task_id: str) -> str:
        """Supabase 模式：上传图片到 Storage"""
        from backend.utils.supabase_client import upload_image

        safe_task_id = validate_safe_id(task_id, "task_id")

        # 上传原图
        url = upload_image(safe_task_id, filename, image_data)
        if not url:
            raise Exception(f"上传图片失败: {filename}")

        # 生成并上传缩略图
        thumbnail_data = compress_image(image_data, max_size_kb=50)
        thumbnail_filename = f"thumb_{filename}"
        upload_image(safe_task_id, thumbnail_filename, thumbnail_data)

        logger.debug(f"图片已上传到 Supabase Storage: {safe_task_id}/{filename}")
        return url

    def _save_image_local(self, image_data: bytes, filename: str, task_dir: str) -> str:
        """本地模式：保存图片到本地文件系统"""
        if not task_dir:
            raise ValueError("任务目录未设置")

        os.makedirs(task_dir, exist_ok=True)
        # 保存原图
        filepath = os.path.join(task_dir, filename)
        with open(filepath, "wb") as f:
            f.write(image_data)

        # 生成缩略图（50KB左右）
        thumbnail_data = compress_image(image_data, max_size_kb=50)
        thumbnail_filename = f"thumb_{filename}"
        thumbnail_path = os.path.join(task_dir, thumbnail_filename)
        with open(thumbnail_path, "wb") as f:
            f.write(thumbnail_data)

        return filepath

    def _generate_single_image(
        self,
        page: Dict,
        task_id: str,
        reference_image: Optional[bytes] = None,
        retry_count: int = 0,
        full_outline: str = "",
        user_images: Optional[List[bytes]] = None,
        user_topic: str = "",
        custom_prompt: str = "",
        system_prompt: str = "",
    ) -> Tuple[int, bool, Optional[str], Optional[str], Optional[bytes]]:
        """
        生成单张图片（带自动重试）

        Args:
            page: 页面数据
            task_id: 任务ID
            reference_image: 参考图片（封面图）
            retry_count: 当前重试次数
            full_outline: 完整的大纲文本
            user_images: 用户上传的参考图片列表
            user_topic: 用户原始输入
            custom_prompt: 用户自定义提示词（可选）
            system_prompt: 用户自定义系统提示词（可选）

        Returns:
            (index, success, filename, error_message, image_bytes)
        """
        index = page["index"]
        page_type = page["type"]
        page_content = page["content"]
        image_suggestion = self._extract_image_suggestion(page)
        page_specific_image_data = None

        # 页面级参考图（Base64）优先于封面参考图
        if page.get("user_image"):
            try:
                image_b64 = page["user_image"]
                if "," in image_b64:
                    image_b64 = image_b64.split(",", 1)[1]
                page_specific_image_data = base64.b64decode(image_b64)
                if page_specific_image_data:
                    page_specific_image_data = compress_image(page_specific_image_data, max_size_kb=200)
            except Exception as e:
                logger.warning(f"解析页面级参考图失败，已忽略: index={index}, error={e}")
                page_specific_image_data = None

        try:
            if not self.generator:
                raise ValueError("未找到可用的图片生成服务商配置，请在系统设置中配置图片服务商")
            logger.debug(f"生成图片 [{index}]: type={page_type}")

            # 根据配置选择模板（短 prompt 或完整 prompt）
            if self.use_short_prompt and self.prompt_template_short:
                # 短 prompt 模式：只包含页面类型和内容
                prompt = self.prompt_template_short.format(
                    page_content=page_content,
                    page_type=page_type
                )
                logger.debug(f"  使用短 prompt 模式 ({len(prompt)} 字符)")
            else:
                # 完整 prompt 模式：包含大纲和用户需求
                prompt = self.prompt_template.format(
                    page_content=page_content,
                    page_type=page_type,
                    full_outline=full_outline,
                    user_topic=user_topic if user_topic else "未提供"
                )

            # 本页配图建议（来自大纲阶段 AI 结果）：
            # 高优先级注入到图片 prompt，兼容 image_suggestion / imageSuggestion 两种字段名。
            if image_suggestion:
                prompt += (
                    "\n\n【本页配图建议（高优先级）】\n"
                    f"{image_suggestion}\n"
                    "请严格参考以上建议生成本页图片，同时保持与整组图片的风格一致。"
                )

            normalized_system_prompt = (system_prompt or "").strip()
            if normalized_system_prompt:
                # 限制长度，防止超长输入导致模型上下文污染。
                prompt += (
                    "\n\n【系统提示词（高优先级）】\n"
                    f"{normalized_system_prompt[:2000]}\n"
                    "请在不违背安全与合规约束前提下，优先遵守以上系统要求。"
                )

            normalized_custom_prompt = (custom_prompt or "").strip()
            if normalized_custom_prompt:
                # 限制长度，防止超长输入导致模型上下文污染。
                prompt += (
                    "\n\n【用户自定义提示词（高优先级）】\n"
                    f"{normalized_custom_prompt[:2000]}\n"
                    "请优先满足以上自定义要求，并与页面内容和整体风格保持一致。"
                )

            prompt_fingerprint = hashlib.sha1(prompt.encode('utf-8')).hexdigest()[:12]
            logger.debug(
                f"  prompt[{index}] sha1={prompt_fingerprint} preview={prompt[:120].replace(chr(10), ' ')}"
            )

            if page_specific_image_data:
                prompt += "\n\n【参考图要求】请基于我提供的页面参考图，保持主体构图和视角一致，并结合页面内容优化细节。"

            primary_reference_image = page_specific_image_data if page_specific_image_data else reference_image

            # 调用生成器生成图片
            if self.provider_config.get('type') == 'google_genai':
                logger.debug(f"  使用 Google GenAI 生成器")
                image_data = self.generator.generate_image(
                    prompt=prompt,
                    aspect_ratio=self.provider_config.get('default_aspect_ratio', '3:4'),
                    temperature=self.provider_config.get('temperature', 1.0),
                    model=self.provider_config.get('model', 'gemini-3-pro-image-preview'),
                    reference_image=primary_reference_image,
                )
            elif self.provider_config.get('type') == 'dashscope':
                # DashScope：通过 use_style_transfer 开关控制是否启用图像编辑模式
                # 默认关闭，使用统一的文生图模式保证分辨率一致性
                use_style_transfer = self.provider_config.get('use_style_transfer', False)

                if use_style_transfer and primary_reference_image is not None:
                    logger.debug(f"  使用 DashScope 图像编辑生成器 (风格迁移模式)")
                    # 动态创建图像编辑生成器
                    edit_generator = ImageGeneratorFactory.create('dashscope_edit', self.provider_config)
                    image_data = edit_generator.generate_image(
                        prompt=prompt,
                        reference_image=primary_reference_image,
                        model=self.provider_config.get('edit_model', 'wan2.5-i2i-preview'),
                        size=self.provider_config.get('size'),
                        negative_prompt=self.provider_config.get('negative_prompt'),
                        prompt_extend=self.provider_config.get('prompt_extend', True),
                        watermark=self.provider_config.get('watermark', False),
                        n=1,
                        style_transfer=True,
                    )
                else:
                    logger.debug(f"  使用 DashScope SDK 生成器 (文生图模式)")
                    image_data = self.generator.generate_image(
                        prompt=prompt,
                        model=self.provider_config.get('model'),
                        size=self.provider_config.get('size'),
                        negative_prompt=self.provider_config.get('negative_prompt'),
                        prompt_extend=self.provider_config.get('prompt_extend', True),
                        watermark=self.provider_config.get('watermark', False),
                        n=self.provider_config.get('n', 1),
                        reference_images=None,
                    )
            elif self.provider_config.get('type') == 'image_api':
                logger.debug(f"  使用 Image API 生成器")
                # Image API 支持多张参考图片
                # 组合参考图片：用户上传的图片 + 封面图
                reference_images = []
                if page_specific_image_data:
                    reference_images.append(page_specific_image_data)
                if user_images:
                    reference_images.extend(user_images)

                base_url = (self.provider_config.get('base_url') or '').lower()
                if reference_image:
                    # SiliconFlow：内容页如果强制使用封面作为参考图，容易导致每页都“像封面”。
                    # 仅当用户显式提供了参考图时，才把封面也拼进去增强风格一致性。
                    if 'siliconflow.cn' in base_url and not user_images:
                        pass
                    else:
                        reference_images.append(reference_image)

                image_data = self.generator.generate_image(
                    prompt=prompt,
                    aspect_ratio=self.provider_config.get('default_aspect_ratio', '3:4'),
                    temperature=self.provider_config.get('temperature', 1.0),
                    model=self.provider_config.get('model', 'nano-banana-2'),
                    reference_images=reference_images if reference_images else None,
                )
            elif self.provider_config.get('type') == 'modelscope':
                logger.debug("  使用 ModelScope 生成器")
                image_data = self.generator.generate_image(prompt=prompt)
            elif self.provider_config.get('type') == 'replicate':
                logger.debug("  使用 Replicate 生成器")
                image_data = self.generator.generate_image(
                    prompt=prompt,
                    aspect_ratio=self.provider_config.get('default_aspect_ratio', '3:4'),
                )
            else:
                logger.debug(f"  使用 OpenAI 兼容生成器")
                image_data = self.generator.generate_image(
                    prompt=prompt,
                    aspect_ratio=self.provider_config.get('default_aspect_ratio', '3:4'),
                    size=self.provider_config.get('default_size', '1024x1024'),
                    model=self.provider_config.get('model'),
                    quality=self.provider_config.get('quality', 'standard'),
                )

            # 保存图片（显式透传 task_id，不依赖实例共享状态，避免并发串写）
            filename = f"{index}.png"
            task_dir: Optional[str] = None
            if not self.is_supabase_mode:
                task_dir = self._resolve_task_dir(task_id)
                os.makedirs(task_dir, exist_ok=True)
            self._save_image(image_data, filename, task_id=task_id, task_dir=task_dir)
            logger.info(f"✅ 图片 [{index}] 生成成功: {filename}")

            return (index, True, filename, None, image_data)

        except Exception as e:
            error_msg = str(e)
            logger.error(f"❌ 图片 [{index}] 生成失败: {error_msg[:200]}")
            return (index, False, None, error_msg, None)

    @staticmethod
    def _extract_image_suggestion(page: Dict) -> str:
        """
        提取并规范化页面配图建议。

        兼容两种命名：
        - image_suggestion（本项目）
        - imageSuggestion（外部/商业版常见）
        """
        if not isinstance(page, dict):
            return ""

        raw = page.get("image_suggestion")
        if raw in (None, ""):
            raw = page.get("imageSuggestion")

        if not isinstance(raw, str):
            return ""

        text = raw.strip()
        if not text:
            return ""

        # 避免异常超长输入污染提示词
        return text[:2000]

    def _generate_with_heartbeat(
        self,
        *args,
        **kwargs
    ) -> Generator[Dict[str, Any], None, Tuple[int, bool, Optional[str], Optional[str], Optional[bytes]]]:
        """
        执行单图生成，并在长耗时阶段持续发出心跳事件，避免 SSE 连接空闲超时。
        """
        with ThreadPoolExecutor(max_workers=1) as executor:
            future = executor.submit(self._generate_single_image, *args, **kwargs)
            while True:
                try:
                    return future.result(timeout=2.0)
                except TimeoutError:
                    yield {
                        "event": "ping",
                        "data": {
                            "message": "generating..."
                        }
                    }

    def generate_images(
        self,
        pages: list,
        task_id: str = None,
        full_outline: str = "",
        user_images: Optional[List[bytes]] = None,
        user_topic: str = "",
        custom_prompt: str = "",
        system_prompt: str = "",
        cancel_check: Optional[Callable[[], bool]] = None,
    ) -> Generator[Dict[str, Any], None, None]:
        """
        生成图片（生成器，支持 SSE 流式返回与取消检测）
        优化版本：先生成封面，然后并发/顺序生成其他页面
        """
        normalized_task_id = (task_id or "").strip() if isinstance(task_id, str) or task_id is None else str(task_id).strip()
        if not normalized_task_id:
            task_id = f"task_{uuid.uuid4().hex[:8]}"
        else:
            task_id = validate_safe_id(normalized_task_id, "task_id")

        logger.info(f"开始图片生成任务: task_id={task_id}, pages={len(pages)}")

        if self.is_supabase_mode:
            logger.debug(f"Supabase 存储模式: task_id={task_id}")
        else:
            task_dir = self._resolve_task_dir(task_id)
            os.makedirs(task_dir, exist_ok=True)
            logger.debug(f"任务目录: {task_dir}")

        total = len(pages)
        generated_images = []
        failed_pages = []
        cover_image_data = None

        # 压缩用户上传的参考图到200KB以内（减少内存和传输开销）
        compressed_user_images = None
        if user_images:
            compressed_user_images = [compress_image(img, max_size_kb=200) for img in user_images]

        # 线程安全写入有界任务状态
        self._set_task_state(
            task_id,
            {
                "pages": pages,
                "generated": {},
                "failed": {},
                "cover_image": None,
                "full_outline": full_outline,
                "user_images": compressed_user_images,
                "user_topic": user_topic,
                "custom_prompt": custom_prompt,
                "system_prompt": system_prompt,
            },
        )

        # ==================== 第一阶段：生成封面 ====================
        cover_page = None
        other_pages = []

        for page in pages:
            if page["type"] == "cover":
                cover_page = page
            else:
                other_pages.append(page)

        # 如果没有封面，使用第一页作为封面
        if cover_page is None and len(pages) > 0:
            cover_page = pages[0]
            other_pages = pages[1:]

        if cover_page:
            # 发送封面生成进度
            yield {
                "event": "progress",
                "data": {
                    "index": cover_page["index"],
                    "status": "generating",
                    "message": "正在生成封面...",
                    "current": 1,
                    "total": total,
                    "phase": "cover"
                }
            }

            # 生成封面（使用用户上传的图片作为参考）
            index, success, filename, error, cover_image_bytes = yield from self._generate_with_heartbeat(
                cover_page, task_id, reference_image=None, full_outline=full_outline,
                user_images=compressed_user_images,
                user_topic=user_topic,
                custom_prompt=custom_prompt,
                system_prompt=system_prompt,
            )

            if success:
                generated_images.append(filename)

                # 保存封面图片作为参考（压缩到200KB以内）
                if cover_image_bytes:
                    cover_image_data = compress_image(cover_image_bytes, max_size_kb=200)
                self._record_task_success(task_id, index, filename, cover_image=cover_image_data)

                yield {
                    "event": "complete",
                    "data": {
                        "index": index,
                        "status": "done",
                        "image_url": f"/api/images/{task_id}/{filename}",
                        "phase": "cover"
                    }
                }

                # 封面生成后可中断等待，避免速率限制
                if self.REQUEST_DELAY > 0 and other_pages:
                    logger.info(f"封面生成完成，等待 {self.REQUEST_DELAY} 秒后生成内容页...")
                    yield {
                        "event": "progress",
                        "data": {
                            "status": "waiting",
                            "message": f"等待 {self.REQUEST_DELAY} 秒后开始生成内容页...",
                            "current": 1,
                            "total": total,
                            "phase": "cover"
                        }
                    }
                    if self._sleep_interruptible(self.REQUEST_DELAY, cancel_check):
                        logger.info(f"图片任务已取消，终止后续等待: task_id={task_id}")
                        return
            else:
                failed_pages.append(cover_page)
                self._record_task_failure(task_id, index, error)

                yield {
                    "event": "error",
                    "data": {
                        "index": index,
                        "status": "error",
                        "message": error,
                        "retryable": True,
                        "phase": "cover"
                    }
                }

        # ==================== 第二阶段：生成其他页面 ====================
        if other_pages:
            # 检查是否启用高并发模式
            if 'high_concurrency' in self.provider_config:
                high_concurrency = bool(self.provider_config.get('high_concurrency'))
            else:
                high_concurrency = os.getenv('GEMINI_HIGH_CONCURRENCY', 'false').lower() == 'true'

            provider_type = (self.provider_config.get('type') or '').lower()
            base_url = (self.provider_config.get('base_url') or '').lower()
            if high_concurrency and provider_type == 'image_api' and 'siliconflow.cn' in base_url:
                high_concurrency = False
            if high_concurrency and provider_type == 'dashscope':
                high_concurrency = False

            if high_concurrency:
                # 高并发模式：并行生成
                yield {
                    "event": "progress",
                    "data": {
                        "status": "batch_start",
                        "message": f"开始并发生成 {len(other_pages)} 页内容...",
                        "current": len(generated_images),
                        "total": total,
                        "phase": "content"
                    }
                }

                # 使用线程池并发生成
                with ThreadPoolExecutor(max_workers=self.MAX_CONCURRENT) as executor:
                    # 提交所有任务
                    future_to_page = {
                        executor.submit(
                            self._generate_single_image,
                            page,
                            task_id,
                            cover_image_data,  # 使用封面作为参考
                            0,  # retry_count
                            full_outline,  # 传入完整大纲
                            compressed_user_images,  # 用户上传的参考图片（已压缩）
                            user_topic,  # 用户原始输入
                            custom_prompt,  # 用户自定义提示词
                            system_prompt,  # 用户自定义系统提示词
                        ): page
                        for page in other_pages
                    }

                    # 发送每个页面的进度
                    for page in other_pages:
                        yield {
                            "event": "progress",
                            "data": {
                                "index": page["index"],
                                "status": "generating",
                                "current": len(generated_images) + 1,
                                "total": total,
                                "phase": "content"
                            }
                        }

                    # 收集结果
                    for future in as_completed(future_to_page):
                        if cancel_check is not None and cancel_check():
                            for pending in future_to_page:
                                pending.cancel()
                            logger.info(f"并发图片任务收到取消信号，已中止: task_id={task_id}")
                            return
                        page = future_to_page[future]
                        try:
                            index, success, filename, error, _ = future.result()

                            if success:
                                generated_images.append(filename)
                                self._record_task_success(task_id, index, filename)

                                yield {
                                    "event": "complete",
                                    "data": {
                                        "index": index,
                                        "status": "done",
                                        "image_url": f"/api/images/{task_id}/{filename}",
                                        "phase": "content"
                                    }
                                }
                            else:
                                failed_pages.append(page)
                                self._record_task_failure(task_id, index, error)

                                yield {
                                    "event": "error",
                                    "data": {
                                        "index": index,
                                        "status": "error",
                                        "message": error,
                                        "retryable": True,
                                        "phase": "content"
                                    }
                                }

                        except Exception as e:
                            failed_pages.append(page)
                            error_msg = str(e)
                            self._record_task_failure(task_id, page["index"], error_msg)

                            yield {
                                "event": "error",
                                "data": {
                                    "index": page["index"],
                                    "status": "error",
                                    "message": error_msg,
                                    "retryable": True,
                                    "phase": "content"
                                }
                            }
            else:
                # 顺序模式：逐个生成
                yield {
                    "event": "progress",
                    "data": {
                        "status": "batch_start",
                        "message": f"开始顺序生成 {len(other_pages)} 页内容...",
                        "current": len(generated_images),
                        "total": total,
                        "phase": "content"
                    }
                }

                for i, page in enumerate(other_pages):
                    if cancel_check is not None and cancel_check():
                        logger.info(f"顺序图片任务收到取消信号，已中止: task_id={task_id}")
                        return
                    # 在非第一张图片前添加可取消延迟，避免触发速率限制
                    if i > 0 and self.REQUEST_DELAY > 0:
                        logger.info(f"等待 {self.REQUEST_DELAY} 秒后生成下一张图片（避免速率限制）...")
                        yield {
                            "event": "progress",
                            "data": {
                                "index": page["index"],
                                "status": "waiting",
                                "message": f"等待 {self.REQUEST_DELAY} 秒（避免 API 速率限制）...",
                                "current": len(generated_images),
                                "total": total,
                                "phase": "content"
                            }
                        }
                        if self._sleep_interruptible(self.REQUEST_DELAY, cancel_check):
                            logger.info(f"顺序图片任务在等待阶段取消，已中止: task_id={task_id}")
                            return

                    # 发送生成进度
                    yield {
                        "event": "progress",
                        "data": {
                            "index": page["index"],
                            "status": "generating",
                            "current": len(generated_images) + 1,
                            "total": total,
                            "phase": "content"
                        }
                    }

                    # 生成单张图片（带心跳保活）
                    index, success, filename, error, _ = yield from self._generate_with_heartbeat(
                        page,
                        task_id,
                        cover_image_data,
                        0,
                        full_outline,
                        compressed_user_images,
                        user_topic,
                        custom_prompt,
                        system_prompt,
                    )

                    if success:
                        generated_images.append(filename)
                        self._record_task_success(task_id, index, filename)

                        yield {
                            "event": "complete",
                            "data": {
                                "index": index,
                                "status": "done",
                                "image_url": f"/api/images/{task_id}/{filename}",
                                "phase": "content"
                            }
                        }
                    else:
                        failed_pages.append(page)
                        self._record_task_failure(task_id, index, error)

                        yield {
                            "event": "error",
                            "data": {
                                "index": index,
                                "status": "error",
                                "message": error,
                                "retryable": True,
                                "phase": "content"
                            }
                        }

        # ==================== 完成 ====================
        yield {
            "event": "finish",
            "data": {
                "success": len(failed_pages) == 0,
                "task_id": task_id,
                "images": generated_images,
                "total": total,
                "completed": len(generated_images),
                "failed": len(failed_pages),
                "failed_indices": [p["index"] for p in failed_pages]
            }
        }

    def retry_single_image(
        self,
        task_id: str,
        page: Dict,
        use_reference: bool = True,
        full_outline: str = "",
        user_topic: str = "",
        custom_prompt: str = "",
        system_prompt: str = "",
    ) -> Dict[str, Any]:
        """
        重试生成单张图片

        Args:
            task_id: 任务ID
            page: 页面数据
            use_reference: 是否使用封面作为参考
            full_outline: 完整大纲文本（从前端传入）
            user_topic: 用户原始输入（从前端传入）
            custom_prompt: 用户自定义提示词（从前端传入）
            system_prompt: 用户自定义系统提示词（从前端传入）

        Returns:
            生成结果
        """
        safe_task_id = validate_safe_id(task_id, "task_id")
        task_dir: Optional[str] = None
        if not self.is_supabase_mode:
            task_dir = self._resolve_task_dir(safe_task_id)
            os.makedirs(task_dir, exist_ok=True)

        reference_image = None
        user_images = None

        # 首先尝试从任务状态中获取上下文（加锁读取快照）
        task_state = self.get_task_state(safe_task_id)
        if task_state:
            if use_reference:
                reference_image = task_state.get("cover_image")
            if not full_outline:
                full_outline = task_state.get("full_outline", "")
            if not user_topic:
                user_topic = task_state.get("user_topic", "")
            if not custom_prompt:
                custom_prompt = task_state.get("custom_prompt", "")
            if not system_prompt:
                system_prompt = task_state.get("system_prompt", "")
            user_images = task_state.get("user_images")

        # 如果任务状态中没有封面图，且处于本地模式，尝试从文件系统加载
        if use_reference and reference_image is None and task_dir is not None:
            cover_path = os.path.join(task_dir, "0.png")
            if os.path.exists(cover_path):
                with open(cover_path, "rb") as f:
                    cover_data = f.read()
                reference_image = compress_image(cover_data, max_size_kb=200)

        index, success, filename, error, _ = self._generate_single_image(
            page,
            safe_task_id,
            reference_image,
            0,
            full_outline,
            user_images,
            user_topic,
            custom_prompt,
            system_prompt,
        )

        if success:
            self._record_task_success(safe_task_id, index, filename)

            return {
                "success": True,
                "index": index,
                "image_url": f"/api/images/{safe_task_id}/{filename}"
            }
        else:
            return {
                "success": False,
                "index": index,
                "error": error,
                "retryable": True
            }

    def retry_failed_images(
        self,
        task_id: str,
        pages: List[Dict],
        custom_prompt: str = "",
        system_prompt: str = "",
    ) -> Generator[Dict[str, Any], None, None]:
        """
        批量重试失败的图片

        Args:
            task_id: 任务ID
            pages: 需要重试的页面列表

        Yields:
            进度事件
        """
        safe_task_id = validate_safe_id(task_id, "task_id")
        task_state = self.get_task_state(safe_task_id)
        reference_image = task_state.get("cover_image") if task_state else None

        total = len(pages)
        success_count = 0
        failed_count = 0

        yield {
            "event": "retry_start",
            "data": {
                "total": total,
                "message": f"开始重试 {total} 张失败的图片"
            }
        }

        # 从任务状态中获取上下文信息
        full_outline = task_state.get("full_outline", "") if task_state else ""
        user_topic = task_state.get("user_topic", "") if task_state else ""
        persisted_custom_prompt = task_state.get("custom_prompt", "") if task_state else ""
        persisted_system_prompt = task_state.get("system_prompt", "") if task_state else ""
        user_images = task_state.get("user_images") if task_state else None

        effective_custom_prompt = str(custom_prompt or persisted_custom_prompt or "").strip()
        effective_system_prompt = str(system_prompt or persisted_system_prompt or "").strip()

        with self._task_states_lock:
            if safe_task_id in self._task_states:
                self._task_states[safe_task_id]["custom_prompt"] = effective_custom_prompt
                self._task_states[safe_task_id]["system_prompt"] = effective_system_prompt

        with ThreadPoolExecutor(max_workers=self.MAX_CONCURRENT) as executor:
            future_to_page = {
                executor.submit(
                    self._generate_single_image,
                    page,
                    safe_task_id,
                    reference_image,
                    0,  # retry_count
                    full_outline,  # 传入完整大纲
                    user_images,
                    user_topic,
                    effective_custom_prompt,
                    effective_system_prompt,
                ): page
                for page in pages
            }

            for future in as_completed(future_to_page):
                page = future_to_page[future]
                try:
                    index, success, filename, error, _ = future.result()

                    if success:
                        success_count += 1
                        self._record_task_success(safe_task_id, index, filename)

                        yield {
                            "event": "complete",
                            "data": {
                                "index": index,
                                "status": "done",
                                "image_url": f"/api/images/{safe_task_id}/{filename}"
                            }
                        }
                    else:
                        failed_count += 1
                        yield {
                            "event": "error",
                            "data": {
                                "index": index,
                                "status": "error",
                                "message": error,
                                "retryable": True
                            }
                        }

                except Exception as e:
                    failed_count += 1
                    yield {
                        "event": "error",
                        "data": {
                            "index": page["index"],
                            "status": "error",
                            "message": str(e),
                            "retryable": True
                        }
                    }

        yield {
            "event": "retry_finish",
            "data": {
                "success": failed_count == 0,
                "total": total,
                "completed": success_count,
                "failed": failed_count
            }
        }

    def regenerate_image(
        self,
        task_id: str,
        page: Dict,
        use_reference: bool = True,
        full_outline: str = "",
        user_topic: str = "",
        custom_prompt: str = "",
        system_prompt: str = "",
    ) -> Dict[str, Any]:
        """
        重新生成图片（用户手动触发，即使成功的也可以重新生成）

        Args:
            task_id: 任务ID
            page: 页面数据
            use_reference: 是否使用封面作为参考
            full_outline: 完整大纲文本
            user_topic: 用户原始输入
            custom_prompt: 用户自定义提示词
            system_prompt: 用户自定义系统提示词

        Returns:
            生成结果
        """
        return self.retry_single_image(
            task_id, page, use_reference,
            full_outline=full_outline,
            user_topic=user_topic,
            custom_prompt=custom_prompt,
            system_prompt=system_prompt,
        )

    def get_image_path(self, task_id: str, filename: str) -> str:
        """获取经沙箱校验的图片路径或公开 URL。"""
        safe_task_id = validate_safe_id(task_id, "task_id")
        safe_filename = validate_safe_id(filename, "filename")
        if self.is_supabase_mode:
            from backend.utils.supabase_client import get_image_url
            return get_image_url(safe_task_id, safe_filename)
        candidate = str(resolve_within(self.history_root_dir, safe_task_id, safe_filename))
        if not os.path.exists(candidate):
            project_history = os.path.join(
                os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__)))),
                "history"
            )
            fallback = str(resolve_within(project_history, safe_task_id, safe_filename))
            if os.path.exists(fallback):
                return fallback
        return candidate

    def get_task_state(self, task_id: str) -> Optional[Dict]:
        """线程安全获取任务状态副本。"""
        with self._task_states_lock:
            state = self._task_states.get(task_id)
            return dict(state) if state is not None else None

    def cleanup_task(self, task_id: str):
        """线程安全清理任务状态（释放内存）。"""
        with self._task_states_lock:
            self._task_states.pop(task_id, None)


# 全局服务实例
_service_instance = None

def get_image_service() -> ImageService:
    """获取全局图片生成服务实例"""
    global _service_instance
    if _service_instance is None:
        _service_instance = ImageService()
    return _service_instance

def reset_image_service():
    """重置全局服务实例（配置更新后调用）"""
    global _service_instance
    _service_instance = None

