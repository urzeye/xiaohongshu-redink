"""
配置管理相关 API 路由

包含功能：
- 获取当前配置（含只读 meta 本地配置透明度信息）
- 更新配置（保留 ${ENV_VAR}、拦截脱敏掩码、支持 _clear_api_key）
- 重载配置与合并推荐预设
- 测试服务商连接（支持显式 category 区分同名协议）
"""

from __future__ import annotations

import logging
import os
from copy import deepcopy
from pathlib import Path
from typing import Any

from flask import Blueprint, request

from backend.application.services import (
    get_image_generation_application_service,
    get_search_application_service,
)
from backend.config import get_config_service
from backend.interfaces.http import json_response
from backend.middleware import require_auth

from .utils import is_masked_api_key, mask_api_key, prepare_providers_for_response

logger = logging.getLogger(__name__)
config_service = get_config_service()
search_application_service: Any = None

# 配置标识（保留 Path 形式，兼容现有调用签名）
CONFIG_DIR = Path(__file__).parent.parent.parent
IMAGE_CONFIG_PATH = CONFIG_DIR / "image_providers.yaml"
TEXT_CONFIG_PATH = CONFIG_DIR / "text_providers.yaml"
SEARCH_CONFIG_PATH = CONFIG_DIR / "search_providers.yaml"

_CONFIG_NAME_BY_PATH = {
    IMAGE_CONFIG_PATH: "image_providers",
    TEXT_CONFIG_PATH: "text_providers",
    SEARCH_CONFIG_PATH: "search_providers",
}

_SEARCH_PROVIDER_TYPES = {"firecrawl", "exa", "tavily", "perplexity", "bing"}
_TEXT_PROVIDER_TYPES = {"google_gemini", "openai_compatible", "openai"}
_IMAGE_PROVIDER_TYPES = {
    "google_genai",
    "image_api",
    "dashscope",
    "modelscope",
    "replicate",
    "openai_compatible",
    "openai",
}
_EPHEMERAL_KEYS = ("api_key_env", "api_key_masked", "_has_api_key", "_clear_api_key")


def _get_search_app_service() -> Any:
    """延迟获取搜索应用服务，避免模块导入期固化，同时兼容单测 patch。"""
    return search_application_service or get_search_application_service()


def create_config_blueprint():
    """创建配置路由蓝图（工厂函数，支持多次调用）"""
    config_bp = Blueprint("config", __name__)

    # ==================== 配置读写 ====================

    @config_bp.route("/config", methods=["GET"])
    def get_config():
        """
        获取当前配置

        返回：
        - success: 是否成功
        - config: 配置对象
          - text_generation: 文本生成配置
          - image_generation: 图片生成配置
          - search: 通用搜索配置
        - meta: 本地配置与运行环境只读元数据
        """
        try:
            image_config = _read_config(
                IMAGE_CONFIG_PATH,
                {"active_provider": "google_genai", "providers": {}},
            )
            text_config = _read_config(
                TEXT_CONFIG_PATH,
                {"active_provider": "google_gemini", "providers": {}},
            )

            search_config = config_service.load_search_providers_config()
            search_providers = search_config.get("providers", {})
            search_response = {
                "active_provider": search_config.get("active_provider", "bing"),
                "auto_test_on_startup": bool(search_config.get("auto_test_on_startup", False)),
                "max_results": search_config.get("max_results", 10),
                "timeout_seconds": search_config.get("timeout_seconds", 5),
                "providers": _prepare_search_providers_for_response(search_providers),
            }

            return json_response(
                {
                    "success": True,
                    "config": {
                        "text_generation": {
                            "active_provider": text_config.get("active_provider", ""),
                            "providers": prepare_providers_for_response(text_config.get("providers", {})),
                        },
                        "image_generation": {
                            "active_provider": image_config.get("active_provider", ""),
                            "providers": prepare_providers_for_response(image_config.get("providers", {})),
                        },
                        "search": search_response,
                    },
                    "meta": config_service.get_config_meta(),
                },
                200,
            )

        except Exception as e:
            return json_response({"success": False, "error": f"获取配置失败: {str(e)}"}, 500)

    @config_bp.route("/config", methods=["POST"])
    @require_auth
    def update_config():
        """
        更新配置

        请求体：
        - image_generation: 图片生成配置（可选）
        - text_generation: 文本生成配置（可选）
        - search: 搜索配置（可选）
        """
        try:
            data = request.get_json(silent=True)
            if not isinstance(data, dict):
                return json_response({"success": False, "error": "请求体必须为 JSON 对象"}, 400)

            if "image_generation" in data:
                _update_provider_config(IMAGE_CONFIG_PATH, data["image_generation"])

            if "text_generation" in data:
                _update_provider_config(TEXT_CONFIG_PATH, data["text_generation"])

            if "search" in data:
                _update_search_config(data["search"])

            _clear_config_cache()

            return json_response({"success": True, "message": "配置已保存"}, 200)

        except Exception as e:
            return json_response({"success": False, "error": f"更新配置失败: {str(e)}"}, 500)

    @config_bp.route("/config/reload", methods=["POST"])
    @require_auth
    def reload_config():
        """重新加载配置（清除内存缓存，重新读取 YAML 或环境变量）"""
        try:
            from backend.config.settings import _load_dotenv_file

            _load_dotenv_file()
            _clear_config_cache()
            return get_config()
        except Exception as e:
            return json_response({"success": False, "error": f"重新加载配置失败: {str(e)}"}, 500)

    @config_bp.route("/config/reset-defaults", methods=["POST"])
    @require_auth
    def reset_defaults():
        """载入或补充推荐的主流服务商预设（非破坏性合并，保留用户所有自定义字段与 ${ENV_VAR} 占位符）"""
        try:
            from backend.config.settings import Config

            default_text = Config._default_text_providers_config()
            default_image = Config._default_image_providers_config()
            default_search = Config._default_search_providers_config()

            # 读取未展开环境变量的原始文档，杜绝把 ${ENV_VAR} 明文落盘
            current_text = config_service.load_raw_text_providers_config()
            current_image = config_service.load_raw_image_providers_config()
            current_search = config_service.load_raw_search_providers_config()

            current_text["providers"] = _merge_preset_providers(
                default_text.get("providers", {}),
                current_text.get("providers", {}),
            )
            if not current_text.get("active_provider") or current_text.get("active_provider") not in current_text["providers"]:
                current_text["active_provider"] = default_text.get("active_provider", "deepseek")
            config_service.save_text_providers_config(current_text)

            current_image["providers"] = _merge_preset_providers(
                default_image.get("providers", {}),
                current_image.get("providers", {}),
            )
            if not current_image.get("active_provider") or current_image.get("active_provider") not in current_image["providers"]:
                current_image["active_provider"] = default_image.get("active_provider", "siliconflow_flux")
            config_service.save_image_providers_config(current_image)

            current_search["providers"] = _merge_preset_providers(
                default_search.get("providers", {}),
                current_search.get("providers", {}),
            )
            if not current_search.get("active_provider") or current_search.get("active_provider") not in current_search["providers"]:
                current_search["active_provider"] = default_search.get("active_provider", "bing")
            config_service.save_search_providers_config(current_search)

            _clear_config_cache()
            return get_config()
        except Exception as e:
            return json_response({"success": False, "error": f"载入默认预设失败: {str(e)}"}, 500)

    # ==================== 连接测试 ====================

    @config_bp.route("/config/test", methods=["POST"])
    @require_auth
    def test_connection():
        """
        测试服务商连接

        请求体：
        - type: 服务商类型
        - category: 可选，"text" | "image" | "search"（省略时按 type 推断）
        - provider_name: 服务商名称（用于读取后端已保存的真实 Key）
        - api_key: API Key（可选；为空或包含 **** 时自动回退读取已保存真实 Key）
        - base_url: Base URL（可选）
        - model: 模型名称（可选）
        - endpoint_type: 自定义端点路径（可选）
        """
        try:
            from backend.bootstrap.ssl_compat import ensure_ca_bundle

            ensure_ca_bundle()

            data = request.get_json(silent=True)
            if not isinstance(data, dict):
                return json_response({"success": False, "error": "请求体必须为 JSON 对象"}, 400)

            provider_type = str(data.get("type") or "").strip().lower()
            provider_name = str(data.get("provider_name") or "").strip() or None
            raw_category = data.get("category")
            category = str(raw_category or "").strip().lower() or None

            if not provider_type:
                return json_response({"success": False, "error": "缺少 type 参数"}, 400)
            if category is not None and category not in {"text", "image", "search"}:
                return json_response(
                    {"success": False, "error": f"不支持的 category 参数: {category}（仅支持 text/image/search）"},
                    400,
                )

            resolved_category = _resolve_test_category(provider_type, category)

            raw_api_key = data.get("api_key")
            api_key_str = str(raw_api_key).strip() if isinstance(raw_api_key, str) else ""
            # 严禁将脱敏掩码 **** 发往上游
            if is_masked_api_key(api_key_str):
                api_key_str = ""

            config: dict[str, Any] = {
                "api_key": api_key_str,
                "base_url": str(data.get("base_url") or "").strip() or None,
                "model": str(data.get("model") or "").strip() or None,
                "endpoint_type": str(data.get("endpoint_type") or "").strip() or None,
            }

            # 当未提供真实 api_key 且指定了 provider_name 时，从后端已保存真实配置读取 Key
            if not config["api_key"] and provider_name:
                config = _load_provider_config(provider_type, provider_name, config, category=resolved_category)

            # DashScope 环境变量兜底
            if not config["api_key"] and provider_type in {"dashscope", "dashscope_edit"}:
                env_dashscope = (os.getenv("DASHSCOPE_API_KEY") or "").strip()
                if env_dashscope:
                    config["api_key"] = env_dashscope

            if not config["api_key"] and provider_type not in {"firecrawl", "bing"}:
                return json_response({"success": False, "error": "API Key 未配置"}, 400)

            result = _test_provider_connection(provider_type, config, category=resolved_category)
            return json_response(result, 200 if result["success"] else 400)

        except Exception as e:
            return json_response({"success": False, "error": str(e)}, 400)

    return config_bp


# ==================== 辅助函数 ====================


def _resolve_test_category(provider_type: str, category: str | None) -> str:
    """确定连接测试所属类别：显式传入优先，省略时按协议类型推断。"""
    if category in {"text", "image", "search"}:
        return category
    if provider_type in _SEARCH_PROVIDER_TYPES:
        return "search"
    if provider_type in {"openai_compatible", "openai", "google_gemini"}:
        return "text"
    return "image"


def _merge_preset_providers(
    default_providers: dict[str, Any],
    existing_providers: dict[str, Any],
) -> dict[str, Any]:
    """将默认预设与用户既有服务商做非破坏性合并，保留用户所有自定义字段。"""
    merged: dict[str, Any] = deepcopy(default_providers)
    if not isinstance(existing_providers, dict):
        return merged

    for name, existing_item in existing_providers.items():
        if not isinstance(existing_item, dict):
            continue
        cleaned_existing = {k: deepcopy(v) for k, v in existing_item.items() if k not in _EPHEMERAL_KEYS}
        if name not in merged or not isinstance(merged.get(name), dict):
            merged[name] = cleaned_existing
            continue

        target = merged[name]
        for field, value in cleaned_existing.items():
            if value is None:
                continue
            # 对字符串核心字段，空字符串不覆盖预设默认值；其他非空值与布尔/数值一律保留用户配置
            if field in {"api_key", "base_url", "model", "type", "endpoint_type"} and isinstance(value, str):
                if value.strip():
                    target[field] = value
            else:
                target[field] = value
    return merged


def _prepare_search_providers_for_response(providers: dict) -> dict:
    """搜索服务商脱敏输出（统一复用 routes.utils.mask_api_key）。"""
    if not isinstance(providers, dict):
        return {}

    response: dict[str, Any] = {}
    for name, provider in providers.items():
        if not isinstance(provider, dict):
            continue
        item = provider.copy()
        raw_key = item.get("api_key")
        api_key = raw_key.strip() if isinstance(raw_key, str) else ""
        item["api_key_masked"] = mask_api_key(api_key)
        item["_has_api_key"] = bool(api_key)
        item.pop("api_key", None)
        response[name] = item
    return response


def _read_config(path: Path, default: dict) -> dict:
    """读取展开环境变量后的配置（供展示与连通性测试使用）。"""
    config_name = _CONFIG_NAME_BY_PATH.get(path)
    if config_name == "image_providers":
        data = config_service.load_image_providers_config()
    elif config_name == "text_providers":
        data = config_service.load_text_providers_config()
    elif config_name == "search_providers":
        data = config_service.load_search_providers_config()
    else:
        logger.warning(f"未知配置路径，回退默认值: {path}")
        return deepcopy(default)

    if not isinstance(data, dict):
        return deepcopy(default)
    return deepcopy(data)


def _read_raw_config(path: Path, default: dict) -> dict:
    """读取未展开 ${ENV_VAR} 的原始配置文档（供写回与合并操作使用）。"""
    config_name = _CONFIG_NAME_BY_PATH.get(path)
    if config_name == "image_providers":
        data = config_service.load_raw_image_providers_config()
    elif config_name == "text_providers":
        data = config_service.load_raw_text_providers_config()
    elif config_name == "search_providers":
        data = config_service.load_raw_search_providers_config()
    else:
        logger.warning(f"未知配置路径，回退默认值: {path}")
        return deepcopy(default)

    if not isinstance(data, dict):
        return deepcopy(default)
    return deepcopy(data)


def _write_config(path: Path, config: dict) -> None:
    """写入配置（由配置服务决定是 YAML 还是 Supabase）。"""
    config_name = _CONFIG_NAME_BY_PATH.get(path)
    if config_name == "image_providers":
        config_service.save_image_providers_config(config)
        return
    if config_name == "text_providers":
        config_service.save_text_providers_config(config)
        return
    if config_name == "search_providers":
        config_service.save_search_providers_config(config)
        return

    raise ValueError(f"不支持写入的配置路径: {path}")


def _resolve_saved_api_key(
    incoming_item: dict[str, Any],
    existing_item: dict[str, Any],
) -> str:
    """解析保存时最终应落盘的 api_key，保护真实 Key 与 ${ENV_VAR} 不被空串/空白/**** 覆盖。"""
    if bool(incoming_item.get("_clear_api_key")):
        return ""

    incoming_key = incoming_item.get("api_key")
    existing_key = existing_item.get("api_key") if isinstance(existing_item, dict) else ""
    existing_key_str = existing_key if isinstance(existing_key, str) else ""

    if incoming_key in (None, "", True, False):
        return existing_key_str

    incoming_str = str(incoming_key).strip()
    if not incoming_str or is_masked_api_key(incoming_str):
        return existing_key_str

    return incoming_str


def _update_provider_config(config_path: Path, new_data: dict) -> None:
    """更新服务商配置（基于原始未展开文档合并，保护密钥与环境变量占位符）。"""
    if not isinstance(new_data, dict):
        raise ValueError("服务商配置必须是 JSON 对象")

    existing_config = _read_raw_config(config_path, {"providers": {}})

    if "active_provider" in new_data:
        existing_config["active_provider"] = str(new_data.get("active_provider") or "").strip()

    if "providers" in new_data:
        if not isinstance(new_data["providers"], dict):
            raise ValueError("providers 字段必须是对象")

        existing_providers = existing_config.get("providers", {})
        if not isinstance(existing_providers, dict):
            existing_providers = {}

        sanitized_providers: dict[str, Any] = {}
        for name, raw_provider_config in new_data["providers"].items():
            provider_name = str(name or "").strip()
            if not provider_name or not isinstance(raw_provider_config, dict):
                continue

            current_item = existing_providers.get(provider_name, {})
            provider_item = deepcopy(raw_provider_config)
            resolved_key = _resolve_saved_api_key(provider_item, current_item)
            provider_item["api_key"] = resolved_key

            for ephemeral in _EPHEMERAL_KEYS:
                provider_item.pop(ephemeral, None)

            sanitized_providers[provider_name] = provider_item

        existing_config["providers"] = sanitized_providers

    _write_config(config_path, existing_config)


def _clear_config_cache() -> None:
    """清除配置及各应用层运行时缓存，确保配置修改立即生效。"""
    try:
        config_service.reload()
    except Exception:
        pass

    try:
        get_image_generation_application_service().reset_runtime_cache()
    except Exception:
        pass

    try:
        from backend.application.services import (
            reset_content_application_service,
            reset_outline_application_service,
        )

        reset_outline_application_service()
        reset_content_application_service()
    except Exception:
        pass


def _update_search_config(new_data: dict) -> None:
    """更新通用搜索配置（基于原始未展开文档合并）。"""
    if not isinstance(new_data, dict):
        return

    existing_config = config_service.load_raw_search_providers_config()
    existing_providers = existing_config.get("providers", {})
    if not isinstance(existing_providers, dict):
        existing_providers = {}

    if "providers" in new_data and isinstance(new_data["providers"], dict):
        rebuilt_providers: dict[str, Any] = {}

        for name, incoming in new_data["providers"].items():
            provider_name = str(name or "").strip()
            if not provider_name or not isinstance(incoming, dict):
                continue

            current = existing_providers.get(provider_name, {})
            merged = deepcopy(current) if isinstance(current, dict) else {}
            merged.update(incoming)
            merged["type"] = str(merged.get("type") or provider_name).strip().lower()
            merged["api_key"] = _resolve_saved_api_key(incoming, current)

            for ephemeral in _EPHEMERAL_KEYS:
                merged.pop(ephemeral, None)

            rebuilt_providers[provider_name] = merged

        existing_providers = rebuilt_providers

    if "active_provider" in new_data:
        existing_config["active_provider"] = str(new_data.get("active_provider") or "").strip()

    if "auto_test_on_startup" in new_data:
        existing_config["auto_test_on_startup"] = bool(new_data.get("auto_test_on_startup"))

    if "max_results" in new_data:
        existing_config["max_results"] = new_data.get("max_results")

    if "timeout_seconds" in new_data:
        existing_config["timeout_seconds"] = new_data.get("timeout_seconds")

    existing_config["providers"] = existing_providers
    config_service.save_search_providers_config(existing_config)


def _load_provider_config(
    provider_type: str,
    provider_name: str,
    config: dict,
    category: str | None = None,
) -> dict:
    """从后端已保存的真实配置读取服务商凭据与缺省参数。"""
    resolved_category = _resolve_test_category(provider_type, category)

    if resolved_category == "search":
        search_config = config_service.load_search_providers_config()
        providers = search_config.get("providers", {})
        saved = providers.get(provider_name) or providers.get(provider_type) or {}

        if not config.get("api_key"):
            config["api_key"] = saved.get("api_key")
        if not config.get("base_url"):
            config["base_url"] = saved.get("base_url")
        if not config.get("enabled"):
            config["enabled"] = saved.get("enabled")
        if not config.get("type"):
            config["type"] = saved.get("type") or provider_type
        if not config.get("model"):
            config["model"] = saved.get("model")
        return config

    config_path = TEXT_CONFIG_PATH if resolved_category == "text" else IMAGE_CONFIG_PATH
    yaml_config = _read_config(config_path, {"providers": {}})
    providers = yaml_config.get("providers", {})

    if provider_name in providers and isinstance(providers[provider_name], dict):
        saved = providers[provider_name]
        if not config.get("api_key"):
            config["api_key"] = saved.get("api_key")
        if not config.get("base_url"):
            config["base_url"] = saved.get("base_url")
        if not config.get("model"):
            config["model"] = saved.get("model")
        if not config.get("endpoint_type"):
            config["endpoint_type"] = saved.get("endpoint_type")

    return config


def _test_provider_connection(
    provider_type: str,
    config: dict,
    category: str | None = None,
) -> dict:
    """根据服务商类型与分类路由执行连通性测试。"""
    resolved_category = _resolve_test_category(provider_type, category)
    test_prompt = "请回复'你好，RedInk'"

    if provider_type == "google_genai":
        return _test_google_genai(config)

    if provider_type == "google_gemini":
        return _test_google_gemini(config, test_prompt)

    if provider_type in {"openai_compatible", "openai"}:
        if resolved_category == "image":
            return _test_image_api(config)
        return _test_openai_compatible(config, test_prompt)

    if provider_type == "image_api":
        return _test_image_api(config)

    if provider_type == "dashscope":
        return _test_dashscope(config)

    if provider_type == "modelscope":
        return _test_modelscope(config)

    if provider_type == "replicate":
        return _test_replicate(config)

    if provider_type == "firecrawl":
        return _test_firecrawl(config)

    if provider_type == "exa":
        return _test_exa(config)

    if provider_type == "tavily":
        return _test_tavily(config)

    if provider_type == "perplexity":
        return _test_perplexity(config)

    if provider_type == "bing":
        return _test_bing(config)

    raise ValueError(f"不支持的类型: {provider_type}")


def _build_google_genai_client(config: dict) -> Any:
    """统一构造 Google GenAI 客户端（始终 vertexai=False，支持可选自定义 base_url）。"""
    from google import genai

    client_kwargs: dict[str, Any] = {
        "api_key": config["api_key"],
        "vertexai": False,
    }
    if config.get("base_url"):
        client_kwargs["http_options"] = {
            "base_url": config["base_url"],
            "api_version": "v1beta",
        }
    return genai.Client(**client_kwargs)


def _test_google_genai(config: dict) -> dict:
    """测试 Google GenAI 图片生成服务（真实探活 models.list）。"""
    client = _build_google_genai_client(config)
    try:
        # 只拉取首个模型即可验证凭据与网络连通，避免遍历全量分页
        next(iter(client.models.list()), None)
        return {
            "success": True,
            "message": "连接成功！仅代表连接稳定，不确定是否可以稳定支持图片生成",
        }
    except Exception as e:
        raise Exception(f"连接测试失败: {str(e)}") from e


def _test_google_gemini(config: dict, test_prompt: str) -> dict:
    """测试 Google Gemini 文本生成服务（统一 vertexai=False 真实探活）。"""
    client = _build_google_genai_client(config)
    model = config.get("model") or "gemini-2.0-flash-exp"
    response = client.models.generate_content(
        model=model,
        contents=test_prompt,
    )
    result_text = response.text if hasattr(response, "text") else str(response)
    return _check_response(result_text)


def _test_openai_compatible(config: dict, test_prompt: str) -> dict:
    """测试 OpenAI 兼容接口"""
    import requests

    from backend.utils.url_helper import resolve_api_url

    base_url = config.get("base_url") or "https://api.openai.com"
    endpoint = config.get("endpoint_type") or "/v1/chat/completions"
    url = resolve_api_url(base_url, endpoint, default_endpoint="/v1/chat/completions")

    payload = {
        "model": config.get("model") or "gpt-3.5-turbo",
        "messages": [{"role": "user", "content": test_prompt}],
        "max_tokens": 50,
    }

    response = requests.post(
        url,
        headers={
            "Authorization": f"Bearer {config['api_key']}",
            "Content-Type": "application/json",
        },
        json=payload,
        timeout=30,
    )

    if response.status_code != 200:
        raise Exception(f"HTTP {response.status_code}: {response.text[:200]}")

    result = response.json()
    result_text = result["choices"][0]["message"]["content"]

    return _check_response(result_text)


def _test_dashscope(config: dict) -> dict:
    """轻量测试 DashScope API 连通性（只读 models 探测，不触发真实生图扣费且不修改全局 SDK 状态）。"""
    import requests

    raw_base = (config.get("base_url") or "https://dashscope.aliyuncs.com").strip().rstrip("/")
    # 剥离 /api/v1 或 /compatible-mode/v1 还原服务根域名，再拼兼容模式 /models 探活端点
    for suffix in ("/compatible-mode/v1", "/compatible-mode", "/api/v1", "/api"):
        if raw_base.endswith(suffix):
            raw_base = raw_base[: -len(suffix)].rstrip("/")
            break

    probe_url = f"{raw_base}/compatible-mode/v1/models"
    response = requests.get(
        probe_url,
        headers={"Authorization": f"Bearer {config['api_key']}"},
        timeout=20,
    )

    if response.status_code == 200:
        return {
            "success": True,
            "message": "DashScope 连接成功（轻量鉴权探测通过，未产生生图费用）",
        }
    if response.status_code in (401, 403):
        raise Exception(f"DashScope API Key 认证失败 (HTTP {response.status_code})")
    raise Exception(f"HTTP {response.status_code}: {response.text[:200]}")


def _test_image_api(config: dict) -> dict:
    """测试图片 API 连接"""
    import requests

    from backend.utils.url_helper import build_models_url

    base_url = config.get("base_url") or "https://api.openai.com"
    url = build_models_url(base_url)

    response = requests.get(
        url,
        headers={"Authorization": f"Bearer {config['api_key']}"},
        timeout=30,
    )

    # 若首次请求返回 404，在 /models 与 /v1/models 之间做一次容错互换尝试
    if response.status_code == 404:
        alt_url = None
        if "/v1/models" in url:
            alt_url = url.replace("/v1/models", "/models")
        elif url.endswith("/models"):
            alt_url = url[:-7] + "/v1/models"

        if alt_url and alt_url != url:
            try:
                alt_resp = requests.get(
                    alt_url,
                    headers={"Authorization": f"Bearer {config['api_key']}"},
                    timeout=15,
                )
                if alt_resp.status_code == 200:
                    response = alt_resp
            except Exception:
                pass

    if response.status_code == 200:
        return {
            "success": True,
            "message": "连接成功！仅代表连接稳定，不确定是否可以稳定支持图片生成",
        }
    raise Exception(f"HTTP {response.status_code}: {response.text[:200]}")


def _test_modelscope(config: dict) -> dict:
    """轻量测试 ModelScope API 连通性（GET /v1/models，不触发真实生图任务）。"""
    import requests

    from backend.utils.url_helper import build_models_url

    base_url = (config.get("base_url") or "https://api-inference.modelscope.cn").strip().rstrip("/")
    probe_url = build_models_url(base_url)
    response = requests.get(
        probe_url,
        headers={"Authorization": f"Bearer {config['api_key']}"},
        timeout=20,
    )

    if response.status_code == 200:
        return {
            "success": True,
            "message": "ModelScope 连接成功（轻量鉴权探测通过，未触发实际生图任务）",
        }
    if response.status_code in (401, 403):
        raise Exception(f"ModelScope API Key 认证失败 (HTTP {response.status_code})")
    raise Exception(f"HTTP {response.status_code}: {response.text[:200]}")


def _test_replicate(config: dict) -> dict:
    """测试 Replicate API Key 与模型访问权限。"""
    try:
        import replicate
    except Exception as e:
        raise Exception(f"未安装 replicate 依赖: {e}") from e

    client = replicate.Client(api_token=config["api_key"])
    model_id = config.get("model") or (
        "prunaai/z-image-turbo:"
        "0870559624690b3709350177b9d521d84e54d297026d725358b8f73193429e91"
    )
    model_name = model_id.split(":", 1)[0]

    try:
        model = client.models.get(model_name)
    except Exception as e:
        raise Exception(f"连接失败或模型不可访问: {e}") from e

    return {
        "success": True,
        "message": f"连接成功！模型可访问：{model.owner}/{model.name}",
    }


def _test_firecrawl(config: dict) -> dict:
    """测试 Firecrawl 连接。"""
    result = _get_search_app_service().test_provider_connection(
        "firecrawl",
        {
            "type": "firecrawl",
            "api_key": config.get("api_key"),
            "base_url": config.get("base_url"),
        },
    )
    if not result.get("success"):
        raise Exception(result.get("message") or "Firecrawl 连接失败")
    return result


def _test_exa(config: dict) -> dict:
    """测试 Exa 连接。"""
    result = _get_search_app_service().test_provider_connection(
        "exa",
        {
            "type": "exa",
            "api_key": config.get("api_key"),
            "base_url": config.get("base_url"),
        },
    )
    if not result.get("success"):
        raise Exception(result.get("message") or "Exa 连接失败")
    return result


def _test_tavily(config: dict) -> dict:
    """测试 Tavily 连接。"""
    result = _get_search_app_service().test_provider_connection(
        "tavily",
        {
            "type": "tavily",
            "api_key": config.get("api_key"),
            "base_url": config.get("base_url"),
        },
    )
    if not result.get("success"):
        raise Exception(result.get("message") or "Tavily 连接失败")
    return result


def _test_perplexity(config: dict) -> dict:
    """测试 Perplexity 连接。"""
    result = _get_search_app_service().test_provider_connection(
        "perplexity",
        {
            "type": "perplexity",
            "api_key": config.get("api_key"),
            "base_url": config.get("base_url"),
            "model": config.get("model"),
        },
    )
    if not result.get("success"):
        raise Exception(result.get("message") or "Perplexity 连接失败")
    return result


def _test_bing(config: dict) -> dict:
    """测试 Bing 抓取能力。"""
    result = _get_search_app_service().test_provider_connection(
        "bing",
        {
            "type": "bing",
            "base_url": config.get("base_url"),
        },
    )
    if not result.get("success"):
        raise Exception(result.get("message") or "Bing 连接失败")
    return result


def _check_response(result_text: str) -> dict:
    """检查响应是否符合预期"""
    text = (result_text or "").strip()
    if text:
        return {"success": True, "message": f"连接成功！响应: {text[:100]}"}
    return {"success": False, "error": "模型未返回任何内容"}
