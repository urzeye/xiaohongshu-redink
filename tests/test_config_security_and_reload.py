"""系统设置、本地配置保护、热重载与服务商连接测试契约验证。"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
import yaml
from backend.application.services import get_image_generation_application_service
from backend.config import get_config_service
from backend.config.settings import Config, _load_dotenv_file
from backend.infrastructure.generators.google_genai import GoogleGenAIGenerator
from backend.infrastructure.generators.image_api import ImageApiGenerator
from backend.infrastructure.services.image import ImageService, get_image_service
from backend.routes.config_routes import create_config_blueprint
from backend.utils.text_client import get_text_chat_client
from flask import Flask


def _build_config_client() -> tuple[Flask, object]:
    app = Flask(__name__)
    app.register_blueprint(create_config_blueprint(), url_prefix="/api")
    return app, app.test_client()


def test_get_config_returns_meta_and_default_presets_without_polluting_root(isolate_test_workspace: Path):
    """GET /api/config 应返回完整 meta 契约且首次加载提供完整内置预设。"""
    _, client = _build_config_client()
    res = client.get("/api/config")
    assert res.status_code == 200
    payload = res.get_json()
    assert payload["success"] is True

    # 开箱即含内置主流预设，不被空 .example 屏蔽
    text_providers = payload["config"]["text_generation"]["providers"]
    image_providers = payload["config"]["image_generation"]["providers"]
    assert "deepseek" in text_providers
    assert "qwen" in text_providers
    assert "siliconflow_flux" in image_providers
    assert "dashscope" in image_providers

    # 验证 meta 顶层契约
    meta = payload["meta"]
    assert meta["storage_mode"] == "yaml"
    assert meta["data_dir"] == str(isolate_test_workspace)
    assert isinstance(meta["env_file"], str) and meta["env_file"]
    for key in ("text", "image", "search"):
        file_meta = meta["files"][key]
        assert file_meta["exists"] is False
        assert file_meta["source"] == "default"
        assert str(isolate_test_workspace) in file_meta["path"]

    assert meta["env_overrides"]["redink_data_dir_set"] is True
    assert isinstance(meta["env_overrides"]["auth_enabled"], bool)
    assert isinstance(meta["env_overrides"]["debug"], bool)


def test_config_save_preserves_env_vars_blocks_masked_key_and_supports_clear(
    isolate_test_workspace: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    """保存配置与 reset-defaults 绝不把 ${ENV_VAR} 明文落盘，拦截 **** / 空白，支持 _clear_api_key。"""
    monkeypatch.setenv("MY_SECRET_TEXT_KEY", "sk-real-secret-value-9999")
    monkeypatch.setenv("REDINK_AUTH_TOKEN", "")

    text_yaml = isolate_test_workspace / "text_providers.yaml"
    initial_doc = {
        "active_provider": "deepseek",
        "providers": {
            "deepseek": {
                "type": "openai_compatible",
                "base_url": "https://api.deepseek.com",
                "model": "deepseek-chat",
                "endpoint_type": "/v1/chat/completions",
                "temperature": 0.7,
                "supports_images": False,
                "api_key": "${MY_SECRET_TEXT_KEY}",
            },
            "openai": {
                "type": "openai_compatible",
                "base_url": "https://api.openai.com",
                "model": "gpt-4o-mini",
                "api_key": "sk-plain-1234567890",
            },
        },
    }
    text_yaml.write_text(yaml.safe_dump(initial_doc, allow_unicode=True), encoding="utf-8")

    _, client = _build_config_client()

    # 1. GET /api/config 返回脱敏后的 Key，且 meta 指向 local
    get_res = client.get("/api/config")
    assert get_res.status_code == 200
    get_data = get_res.get_json()
    assert get_data["meta"]["files"]["text"]["exists"] is True
    assert get_data["meta"]["files"]["text"]["source"] == "local"
    ds_view = get_data["config"]["text_generation"]["providers"]["deepseek"]
    assert ds_view["api_key"] == ""
    assert "****" in ds_view["api_key_masked"]
    assert ds_view["_has_api_key"] is True

    # 2. POST /api/config 传入含 **** 脱敏串和纯空白串，同时带入前端辅助键
    post_res = client.post(
        "/api/config",
        json={
            "text_generation": {
                "active_provider": "deepseek",
                "providers": {
                    "deepseek": {
                        "type": "openai_compatible",
                        "base_url": "https://api.deepseek.com",
                        "model": "deepseek-reasoner",
                        "temperature": 0.6,
                        "api_key": "sk-r****9999",  # 脱敏值：必须拦截保留 ${MY_SECRET_TEXT_KEY}
                        "api_key_masked": "sk-r****9999",
                        "_has_api_key": True,
                    },
                    "openai": {
                        "type": "openai_compatible",
                        "base_url": "https://api.openai.com",
                        "model": "gpt-4o-mini",
                        "api_key": "    ",  # 纯空白：必须拦截保留原 Key
                    },
                },
            }
        },
    )
    assert post_res.status_code == 200

    saved_raw = yaml.safe_load(text_yaml.read_text(encoding="utf-8"))
    # ${ENV_VAR} 占位符原样保留，绝不写入明文
    assert saved_raw["providers"]["deepseek"]["api_key"] == "${MY_SECRET_TEXT_KEY}"
    assert saved_raw["providers"]["deepseek"]["model"] == "deepseek-reasoner"
    assert "_has_api_key" not in saved_raw["providers"]["deepseek"]
    assert "api_key_masked" not in saved_raw["providers"]["deepseek"]
    # 空白未覆盖真实 Key
    assert saved_raw["providers"]["openai"]["api_key"] == "sk-plain-1234567890"

    # 3. reset-defaults 同样保留 ${ENV_VAR} 与自定义字段（如 temperature）
    reset_res = client.post("/api/config/reset-defaults")
    assert reset_res.status_code == 200
    after_reset_raw = yaml.safe_load(text_yaml.read_text(encoding="utf-8"))
    assert after_reset_raw["providers"]["deepseek"]["api_key"] == "${MY_SECRET_TEXT_KEY}"
    assert after_reset_raw["providers"]["deepseek"]["temperature"] == 0.6
    assert "qwen" in after_reset_raw["providers"]

    # 4. 显式 _clear_api_key: true 允许清空密钥，且不落盘 _clear_api_key 字段
    clear_res = client.post(
        "/api/config",
        json={
            "text_generation": {
                "active_provider": "deepseek",
                "providers": {
                    "deepseek": {
                        "type": "openai_compatible",
                        "base_url": "https://api.deepseek.com",
                        "model": "deepseek-chat",
                        "api_key": "",
                        "_clear_api_key": True,
                    }
                },
            }
        },
    )
    assert clear_res.status_code == 200
    after_clear_raw = yaml.safe_load(text_yaml.read_text(encoding="utf-8"))
    assert after_clear_raw["providers"]["deepseek"]["api_key"] == ""
    assert "_clear_api_key" not in after_clear_raw["providers"]["deepseek"]


def test_config_reload_requires_auth(monkeypatch: pytest.MonkeyPatch):
    """POST /api/config/reload 必须受 @require_auth 保护。"""
    monkeypatch.setenv("REDINK_AUTH_TOKEN", "secret-reload-token")
    _, client = _build_config_client()

    unauth = client.post("/api/config/reload")
    assert unauth.status_code == 401

    authed = client.post(
        "/api/config/reload",
        headers={"Authorization": "Bearer secret-reload-token"},
    )
    assert authed.status_code == 200
    assert authed.get_json()["success"] is True


def test_image_service_init_without_key_and_hot_reload(
    isolate_test_workspace: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    """无图片 Key 时 ImageService 初始化不崩；保存配置后 ImageGenerationApplicationService 热重载立即生效。"""
    monkeypatch.setenv("REDINK_AUTH_TOKEN", "")
    # 1. 无有效图片 Key 时初始化不抛 UnboundLocalError
    svc = ImageService()
    assert svc.generator is None

    # 2. 获取应用层单例后通过 /api/config 保存新的图片服务商配置
    app_svc = get_image_generation_application_service()
    first_provider = app_svc._image_service.provider_name
    assert first_provider == "siliconflow_flux"

    _, client = _build_config_client()
    save_res = client.post(
        "/api/config",
        json={
            "image_generation": {
                "active_provider": "custom_img",
                "providers": {
                    "custom_img": {
                        "type": "image_api",
                        "base_url": "https://img.example.com",
                        "model": "flux-pro",
                        "api_key": "sk-img-hot-reload-key",
                    }
                },
            }
        },
    )
    assert save_res.status_code == 200

    # 无需重启进程，应用服务动态读到新 ImageService 实例与新配置
    reloaded_img_svc = app_svc._image_service
    assert reloaded_img_svc is get_image_service()
    assert reloaded_img_svc.provider_name == "custom_img"
    assert reloaded_img_svc.provider_config["model"] == "flux-pro"
    assert reloaded_img_svc.generator is not None


@patch("requests.get")
@patch("requests.post")
def test_config_test_category_distinguishes_same_protocol_and_uses_saved_key(
    mock_post: MagicMock,
    mock_get: MagicMock,
    isolate_test_workspace: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    """POST /api/config/test 应按 category 区分同名协议，拦截 **** 并使用后端已存真实 Key 探活。"""
    monkeypatch.setenv("REDINK_AUTH_TOKEN", "")
    (isolate_test_workspace / "image_providers.yaml").write_text(
        yaml.safe_dump(
            {
                "active_provider": "img_openai",
                "providers": {
                    "img_openai": {
                        "type": "openai_compatible",
                        "base_url": "https://img-api.example.com",
                        "model": "gpt-image-1",
                        "api_key": "sk-saved-image-real-key",
                    }
                },
            }
        ),
        encoding="utf-8",
    )
    (isolate_test_workspace / "text_providers.yaml").write_text(
        yaml.safe_dump(
            {
                "active_provider": "txt_openai",
                "providers": {
                    "txt_openai": {
                        "type": "openai_compatible",
                        "base_url": "https://txt-api.example.com",
                        "model": "gpt-4o-mini",
                        "api_key": "sk-saved-text-real-key",
                    }
                },
            }
        ),
        encoding="utf-8",
    )

    mock_get_resp = MagicMock()
    mock_get_resp.status_code = 200
    mock_get.return_value = mock_get_resp

    mock_post_resp = MagicMock()
    mock_post_resp.status_code = 200
    mock_post_resp.json.return_value = {"choices": [{"message": {"content": "你好，RedInk"}}]}
    mock_post.return_value = mock_post_resp

    _, client = _build_config_client()

    # 1. category="image" + 脱敏 **** -> 必须读 image_providers.yaml 真实 Key 走 GET /v1/models
    img_res = client.post(
        "/api/config/test",
        json={
            "category": "image",
            "type": "openai_compatible",
            "provider_name": "img_openai",
            "api_key": "sk-s****-key",
        },
    )
    assert img_res.status_code == 200
    assert mock_get.called
    assert mock_get.call_args[1]["headers"]["Authorization"] == "Bearer sk-saved-image-real-key"
    assert "img-api.example.com" in mock_get.call_args[0][0]
    assert not mock_post.called

    # 2. category="text" + 空 api_key -> 必须读 text_providers.yaml 真实 Key 走 POST chat/completions
    txt_res = client.post(
        "/api/config/test",
        json={
            "category": "text",
            "type": "openai",
            "provider_name": "txt_openai",
            "api_key": "",
        },
    )
    assert txt_res.status_code == 200
    assert mock_post.called
    assert mock_post.call_args[1]["headers"]["Authorization"] == "Bearer sk-saved-text-real-key"
    assert "txt-api.example.com" in mock_post.call_args[0][0]


@patch("requests.get")
def test_dashscope_and_modelscope_lightweight_probe_and_env_fallback(
    mock_get: MagicMock,
    monkeypatch: pytest.MonkeyPatch,
):
    """DashScope/ModelScope 测试走轻量 GET 探活且兼容 DASHSCOPE_API_KEY 兜底。"""
    monkeypatch.setenv("REDINK_AUTH_TOKEN", "")
    monkeypatch.setenv("DASHSCOPE_API_KEY", "sk-dashscope-env-fallback")

    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_get.return_value = mock_resp

    # Settings 兜底校验不提前报错
    cfg = get_config_service().get_image_provider_config("dashscope")
    assert cfg["api_key"] == "sk-dashscope-env-fallback"

    _, client = _build_config_client()
    ds_res = client.post(
        "/api/config/test",
        json={"category": "image", "type": "dashscope", "base_url": "https://dashscope.aliyuncs.com/api/v1"},
    )
    assert ds_res.status_code == 200
    assert mock_get.call_args[0][0] == "https://dashscope.aliyuncs.com/compatible-mode/v1/models"
    assert mock_get.call_args[1]["headers"]["Authorization"] == "Bearer sk-dashscope-env-fallback"

    ms_res = client.post(
        "/api/config/test",
        json={"category": "image", "type": "modelscope", "api_key": "ms-key-123"},
    )
    assert ms_res.status_code == 200
    assert mock_get.call_args[0][0] == "https://api-inference.modelscope.cn/v1/models"


def test_dotenv_does_not_override_external_env_or_copy_example(
    isolate_test_workspace: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    """_load_dotenv_file 使用 override=False 且不再自动把 .env.example 拷贝到 REDINK_DATA_DIR。"""
    monkeypatch.setenv("REDINK_DEBUG", "false")
    _load_dotenv_file()
    assert not (isolate_test_workspace / ".env").exists()

    (isolate_test_workspace / ".env").write_text("REDINK_DEBUG=true\nNEW_TEST_VAR=from_dotenv\n", encoding="utf-8")
    monkeypatch.delenv("NEW_TEST_VAR", raising=False)
    _load_dotenv_file()
    # 外部环境变量不得被覆盖
    import os

    assert os.getenv("REDINK_DEBUG") == "false"
    assert os.getenv("NEW_TEST_VAR") == "from_dotenv"


def test_siliconflow_respects_user_model_and_text_client_respects_supports_images():
    """SiliconFlow 不再强制覆写用户 model；TextChatClient 尊重 supports_images=False；Imagen 支持自定义 base_url。"""
    gen = ImageApiGenerator(
        {
            "api_key": "sk-sf-key",
            "base_url": "https://api.siliconflow.cn",
            "model": "black-forest-labs/FLUX.1-schnell",
            "endpoint_type": "/v1/images/generations",
            "use_size_tag": False,
        }
    )
    captured: dict = {}

    def _fake_post(url, headers=None, json=None, timeout=None):
        captured["payload"] = json
        resp = MagicMock()
        resp.status_code = 200
        resp.json.return_value = {"data": [{"b64_json": "aW1hZ2U="}]}
        return resp

    with patch("requests.post", side_effect=_fake_post):
        out = gen.generate_image("画一只橘猫")
        assert out == b"image"
        assert captured["payload"]["model"] == "black-forest-labs/FLUX.1-schnell"

    # TextChatClient 尊重 supports_images=False
    txt_client = get_text_chat_client(
        {
            "type": "openai_compatible",
            "api_key": "sk-test",
            "base_url": "https://custom-llm.example.com",
            "supports_images": False,
        }
    )
    content = txt_client._build_content_with_images("测试提示", images=[b"fake-png"])
    assert isinstance(content, str)
    assert "supports_images=false" in content

    # GoogleGenAIGenerator Imagen 端点尊重自定义 base_url
    with patch("google.genai.Client", return_value=MagicMock()):
        gg = GoogleGenAIGenerator({"api_key": "gk-123", "base_url": "https://proxy.example.com"})
    with patch("requests.post") as mock_post:
        resp = MagicMock()
        resp.status_code = 200
        resp.json.return_value = {"predictions": [{"bytesBase64Encoded": "aW1n"}]}
        mock_post.return_value = resp
        img_bytes = gg._generate_with_imagen("cat", "3:4", "imagen-3.0-generate-002")
        assert img_bytes == b"img"
        assert mock_post.call_args[0][0] == "https://proxy.example.com/v1beta/models/imagen-3.0-generate-002:predict"

    # genai_client 可正常导入（已修复废弃导入路径）
    from backend.utils import genai_client

    assert callable(genai_client.parse_genai_error)
    assert Config.get_config_storage_mode() == "yaml"
