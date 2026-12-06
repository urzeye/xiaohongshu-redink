"""Text API 客户端封装"""
import time
import random
import base64
import logging
import requests
from functools import wraps
from typing import List, Optional, Union
from .image_compressor import compress_image
from .url_helper import resolve_api_url

logger = logging.getLogger(__name__)


def retry_on_transient_error(max_retries=3, base_delay=2):
    """限流（429）与服务端临时错误（500/502/503/504/网络异常）自动重试装饰器"""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            for attempt in range(max_retries):
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    error_str = str(e)
                    is_transient = (
                        "429" in error_str
                        or "rate" in error_str.lower()
                        or "500" in error_str
                        or "502" in error_str
                        or "503" in error_str
                        or "504" in error_str
                        or "overloaded" in error_str.lower()
                        or "temporarily unavailable" in error_str.lower()
                        or "connection" in error_str.lower()
                        or "timeout" in error_str.lower()
                    )
                    if is_transient and attempt < max_retries - 1:
                        wait_time = (base_delay ** attempt) + random.uniform(0.5, 1.5)
                        summary = error_str.strip().splitlines()[0] if error_str.strip() else "未知异常"
                        logger.warning(
                            f"[重试] 文本生成遇到临时故障: {summary}，"
                            f"{wait_time:.1f}s 后自动重试 (尝试 {attempt + 2}/{max_retries})"
                        )
                        time.sleep(wait_time)
                        continue
                    raise
            raise Exception(
                f"Text API 重试 {max_retries} 次后仍失败。\n"
                "可能原因：\n"
                "1. 上游服务持续过载或临时故障 (503/504)\n"
                "2. API 持续限流或配额不足 (429)\n"
                "3. 网络连接持续异常\n"
                "建议：稍后重试或前往服务商控制台查看接入点状态"
            )
        return wrapper
    return decorator


# 兼容旧命名
retry_on_429 = retry_on_transient_error


class TextChatClient:
    """Text API 客户端封装类"""

    def __init__(
        self,
        api_key: str = None,
        base_url: str = None,
        endpoint_type: str = None,
        supports_images: bool = True,
    ):
        self.api_key = api_key
        if not self.api_key:
            raise ValueError(
                "Text API Key 未配置。\n"
                "解决方案：在系统设置页面编辑文本生成服务商，填写 API Key"
            )

        self.base_url = (base_url or "https://api.openai.com").rstrip('/')
        self.chat_endpoint = resolve_api_url(self.base_url, endpoint_type, default_endpoint='/v1/chat/completions')
        self.supports_images = bool(supports_images)

    def _encode_image_to_base64(self, image_data: bytes) -> str:
        """将图片数据编码为 base64"""
        return base64.b64encode(image_data).decode('utf-8')

    def _build_content_with_images(
        self,
        text: str,
        images: List[Union[bytes, str]] = None
    ) -> Union[str, List[dict]]:
        """
        构建包含图片的 content

        Args:
            text: 文本内容
            images: 图片列表，可以是 bytes（图片数据）或 str（URL）

        Returns:
            如果没有图片，返回纯文本；有图片则返回多模态内容列表
        """
        if not images:
            return text

        # 尊重服务商配置中的 supports_images=false（同时兼容 DeepSeek 官方域名不支持 image_url）
        if not self.supports_images or "deepseek.com" in self.base_url:
            image_info = (
                f"\n\n注意：用户上传了 {len(images)} 张参考图片，"
                "但当前文本服务商未启用图片输入（supports_images=false）或 API 限制，无法直接发送图片数据。"
                "请结合上下文文本描述生成内容。"
            )
            return text + image_info

        content = [{"type": "text", "text": text}]

        for img in images:
            if isinstance(img, bytes):
                # 压缩图片到 200KB 以内
                compressed_img = compress_image(img, max_size_kb=200)
                # 图片数据，转为 base64 data URL
                base64_data = self._encode_image_to_base64(compressed_img)
                image_url = f"data:image/png;base64,{base64_data}"
            else:
                # 已经是 URL
                image_url = img

            content.append({
                "type": "image_url",
                "image_url": {"url": image_url}
            })

        return content

    @retry_on_transient_error(max_retries=3, base_delay=2)
    def generate_text(
        self,
        prompt: str,
        model: str = "gemini-3-pro-preview",
        temperature: float = 1.0,
        max_output_tokens: int = 8000,
        images: List[Union[bytes, str]] = None,
        system_prompt: str = None,
        **kwargs
    ) -> str:
        """
        生成文本（支持图片输入）

        Args:
            prompt: 提示词
            model: 模型名称
            temperature: 温度
            max_output_tokens: 最大输出 token
            images: 图片列表（可选）
            system_prompt: 系统提示词（可选）

        Returns:
            生成的文本
        """
        messages = []

        # 添加系统提示词
        if system_prompt:
            messages.append({
                "role": "system",
                "content": system_prompt
            })

        # 构建用户消息内容
        content = self._build_content_with_images(prompt, images)
        messages.append({
            "role": "user",
            "content": content
        })

        payload = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_output_tokens,
            "stream": False
        }

        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Authorization": f"Bearer {self.api_key}"
        }

        response = requests.post(
            self.chat_endpoint,
            json=payload,
            headers=headers,
            timeout=300  # 5分钟超时
        )

        if response.status_code != 200:
            error_detail = response.text[:500]
            status_code = response.status_code

            # 根据状态码给出更详细的错误信息
            if status_code == 401:
                raise Exception(
                    "❌ API Key 认证失败\n\n"
                    "【可能原因】\n"
                    "1. API Key 无效或已过期\n"
                    "2. API Key 格式错误（复制时可能包含空格）\n"
                    "3. API Key 被禁用或删除\n\n"
                    "【解决方案】\n"
                    "1. 在系统设置页面检查 API Key 是否正确\n"
                    "2. 重新获取 API Key\n"
                    f"\n【请求地址】{self.chat_endpoint}"
                )
            elif status_code == 403:
                raise Exception(
                    "❌ 权限被拒绝\n\n"
                    "【可能原因】\n"
                    "1. API Key 没有访问该模型的权限\n"
                    "2. 账户配额已用尽\n"
                    "3. 区域限制\n\n"
                    "【解决方案】\n"
                    "1. 检查 API 权限配置\n"
                    "2. 尝试使用其他模型\n"
                    f"\n【原始错误】{error_detail[:200]}"
                )
            elif status_code == 404:
                raise Exception(
                    "❌ 模型不存在或 API 端点错误\n\n"
                    "【可能原因】\n"
                    f"1. 模型 '{model}' 不存在或已下线\n"
                    "2. Base URL 配置错误\n\n"
                    "【解决方案】\n"
                    "1. 检查模型名称是否正确\n"
                    "2. 检查 Base URL 配置\n"
                    f"\n【请求地址】{self.chat_endpoint}"
                )
            elif status_code == 429:
                raise Exception(
                    "⏳ API 配额或速率限制\n\n"
                    "【说明】\n"
                    "请求频率过高或配额已用尽。\n\n"
                    "【解决方案】\n"
                    "1. 稍后再试（等待 1-2 分钟）\n"
                    "2. 检查 API 配额使用情况\n"
                    "3. 考虑升级计划获取更多配额"
                )
            elif status_code >= 500:
                raise Exception(
                    f"⚠️ API 服务器错误 ({status_code})\n\n"
                    f"【服务端详情】: {error_detail}\n\n"
                    f"【请求URL】: {self.chat_endpoint}\n\n"
                    f"【请求模型】: {model}\n\n"
                    "【说明】\n"
                    "这是服务端的临时故障，与您的配置无关。\n\n"
                    "【解决方案】\n"
                    "1. 稍等几分钟后重试\n"
                    "2. 如果持续出现，检查服务商状态页"
                )
            else:
                raise Exception(
                    f"❌ API 请求失败 (状态码: {status_code})\n\n"
                    f"【原始错误】\n{error_detail}\n\n"
                    f"【请求地址】{self.chat_endpoint}\n"
                    f"【模型】{model}\n\n"
                    "【通用解决方案】\n"
                    "1. 检查 API Key 是否正确\n"
                    "2. 检查 Base URL 配置\n"
                    "3. 检查模型名称是否正确"
                )

        result = response.json()

        # 提取生成的文本
        if "choices" in result and len(result["choices"]) > 0:
            return result["choices"][0]["message"]["content"]
        else:
            raise Exception(
                f"Text API 响应格式异常：未找到生成的文本。\n"
                f"响应数据: {str(result)[:500]}\n"
                "可能原因：\n"
                "1. API返回格式与OpenAI标准不一致\n"
                "2. 请求被拒绝或过滤\n"
                "3. 模型输出为空\n"
                "建议：检查API文档确认响应格式"
            )


def get_text_chat_client(provider_config: dict):
    """
    获取 Text Chat 客户端实例（根据 type 返回对应客户端）

    Args:
        provider_config: 服务商配置字典
            - type: 服务商类型
              - 'google_gemini': 使用原生 Google Gemini SDK
              - 'openai_compatible': 自定义 OpenAI 兼容接口
              - 'deepseek': DeepSeek
              - 'openai': OpenAI
              - 'moonshot': Moonshot (Kimi)
              - 'zhipu': 智谱 AI
              - 'qwen': 通义千问
              - 'siliconflow': SiliconFlow
            - api_key: API密钥
            - base_url: API基础URL（可选）
            - endpoint_type: 自定义端点路径（可选）

    Returns:
        GenAIClient 或 TextChatClient
    """
    provider_type = provider_config.get('type', 'openai_compatible')
    api_key = provider_config.get('api_key')
    base_url = provider_config.get('base_url')
    endpoint_type = provider_config.get('endpoint_type')

    supports_images = provider_config.get('supports_images', True)

    # Google Gemini 使用原生 SDK
    if provider_type == 'google_gemini':
        from .genai_client import GenAIClient
        return GenAIClient(api_key=api_key, base_url=base_url)

    # 所有其他类型都使用 OpenAI 兼容客户端
    return TextChatClient(
        api_key=api_key,
        base_url=base_url,
        endpoint_type=endpoint_type,
        supports_images=supports_images,
    )
