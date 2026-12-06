import logging
import os
import re
from copy import deepcopy
from pathlib import Path
from typing import Any, Dict, Optional
from urllib.parse import quote

import requests
import yaml
from dotenv import load_dotenv

from backend.domain.ports import ConfigStorePort
from backend.utils.file_utils import atomic_write_yaml

logger = logging.getLogger(__name__)

CONFIG_STORAGE_MODE_ENV = "CONFIG_STORAGE_MODE"
CONFIG_STORAGE_YAML = "yaml"
CONFIG_STORAGE_SUPABASE = "supabase"
DEFAULT_CONFIG_STORAGE_MODE = CONFIG_STORAGE_YAML

CONFIG_SUPABASE_TABLE_ENV = "CONFIG_SUPABASE_TABLE"
DEFAULT_CONFIG_SUPABASE_TABLE = "app_configs"

SEARCH_PROVIDER_FIRECRAWL = "firecrawl"
SEARCH_PROVIDER_EXA = "exa"
SEARCH_PROVIDER_TAVILY = "tavily"
SEARCH_PROVIDER_PERPLEXITY = "perplexity"
SEARCH_PROVIDER_BING = "bing"
DEFAULT_FIRECRAWL_BASE_URL = "https://api.firecrawl.dev"
DEFAULT_EXA_BASE_URL = "https://api.exa.ai"
DEFAULT_TAVILY_BASE_URL = "https://api.tavily.com"
DEFAULT_PERPLEXITY_BASE_URL = "https://api.perplexity.ai"
DEFAULT_BING_BASE_URL = "https://www.bing.com"
DEFAULT_SEARCH_AUTO_TEST_ON_STARTUP = False
DEFAULT_SEARCH_MAX_RESULTS = 10
DEFAULT_SEARCH_TIMEOUT_SECONDS = 5
MIN_SEARCH_MAX_RESULTS = 1
MAX_SEARCH_MAX_RESULTS = 20
MIN_SEARCH_TIMEOUT_SECONDS = 1
MAX_SEARCH_TIMEOUT_SECONDS = 60


def _get_project_root() -> Path:
    """获取项目根目录（处理包安装和直接运行两种情况）"""
    # 优先使用环境变量
    custom_root = os.getenv("REDINK_ROOT")
    if custom_root:
        return Path(custom_root)

    cwd = Path.cwd()

    # 优先识别标准项目标记
    if (cwd / "pyproject.toml").exists() and (cwd / "backend").exists():
        return cwd

    # 兼容旧逻辑：通过配置文件判断根目录
    if (cwd / "text_providers.yaml").exists():
        return cwd

    # 尝试从当前文件推断
    # backend/config/settings.py -> 项目根目录
    config_py = Path(__file__).resolve()
    potential_root = config_py.parent.parent.parent
    if (potential_root / "pyproject.toml").exists():
        return potential_root

    return cwd


def _resolve_env_vars(value: Any) -> Any:
    """递归解析配置值中的环境变量占位符 ${VAR_NAME}"""
    if isinstance(value, str):
        pattern = re.compile(r"\$\{([^}]+)\}")

        def _replace(match: re.Match[str]) -> str:
            var_name = match.group(1)
            env_value = os.getenv(var_name)
            # 未设置时保留占位符，后续由校验阶段给出明确错误
            return env_value if env_value is not None else match.group(0)

        return pattern.sub(_replace, value)
    if isinstance(value, dict):
        return {k: _resolve_env_vars(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_resolve_env_vars(item) for item in value]
    return value


def _contains_unresolved_env_var(value: Any) -> bool:
    """判断字符串中是否仍包含未解析的 ${VAR_NAME} 占位符"""
    return isinstance(value, str) and bool(re.search(r"\$\{[^}]+\}", value))


def resolve_env_file_path() -> Path:
    """解析当前优先使用的 .env 文件路径（优先数据目录，其次项目根目录）。"""
    data_dir_env = (os.getenv("REDINK_DATA_DIR") or "").strip()
    project_root = _get_project_root()
    if data_dir_env:
        data_env_path = Path(data_dir_env) / ".env"
        if data_env_path.is_file():
            return data_env_path
        root_env_path = project_root / ".env"
        if root_env_path.is_file():
            return root_env_path
        return data_env_path
    return project_root / ".env"


def _load_dotenv_file() -> Optional[Path]:
    """统一单入口加载 .env（override=False，绝不覆盖外部已注入的环境变量，也不自动复制 .env.example）。"""
    data_dir_env = (os.getenv("REDINK_DATA_DIR") or "").strip()
    if data_dir_env:
        data_env_path = Path(data_dir_env) / ".env"
        if data_env_path.is_file():
            load_dotenv(data_env_path, override=False)
            logger.info(f"已从数据目录加载 .env 文件: {data_env_path}")
            return data_env_path

    env_path = _get_project_root() / ".env"
    if env_path.is_file():
        load_dotenv(env_path, override=False)
        logger.info(f"已加载 .env 文件: {env_path}")
        return env_path

    load_dotenv(override=False)
    logger.debug(f"未找到 .env 文件: {env_path}，已尝试从工作目录加载（override=False）")
    return None


class BaseConfigStore(ConfigStorePort):
    """配置存储抽象基类。"""

    def load(self, config_name: str, default: Dict[str, Any]) -> Dict[str, Any]:
        raise NotImplementedError

    def save(self, config_name: str, config: Dict[str, Any]) -> None:
        raise NotImplementedError

    def describe(self) -> str:
        return self.__class__.__name__

    def describe_file(self, config_name: str) -> Dict[str, Any]:
        return {"path": config_name, "exists": False, "source": "default"}


class YamlConfigStore(BaseConfigStore):
    """YAML 文件配置存储（默认模式）。"""

    _FILE_MAPPING = {
        "text_providers": "text_providers.yaml",
        "image_providers": "image_providers.yaml",
        "search_providers": "search_providers.yaml",
    }

    def __init__(self, project_root: Path):
        self.project_root = project_root

    def _write_config_path(self, config_name: str) -> Path:
        """解析配置写盘路径：配置了 REDINK_DATA_DIR 时一律落盘至 data_dir。"""
        filename = self._FILE_MAPPING.get(config_name, f"{config_name}.yaml")
        data_dir_env = (os.getenv("REDINK_DATA_DIR") or "").strip()
        if data_dir_env:
            return Path(data_dir_env) / filename
        return self.project_root / filename

    def _read_config_path(self, config_name: str) -> Path:
        """解析配置读取路径：优先 REDINK_DATA_DIR，其次项目根目录。"""
        filename = self._FILE_MAPPING.get(config_name, f"{config_name}.yaml")
        data_dir_env = (os.getenv("REDINK_DATA_DIR") or "").strip()
        if data_dir_env:
            user_path = Path(data_dir_env) / filename
            if user_path.exists():
                return user_path

        project_path = self.project_root / filename
        if project_path.exists():
            return project_path

        if data_dir_env:
            return Path(data_dir_env) / filename
        return project_path

    def _config_path(self, config_name: str) -> Path:
        """向后兼容别名，返回读取路径。"""
        return self._read_config_path(config_name)

    @staticmethod
    def _has_configured_provider_key(data: Dict[str, Any]) -> bool:
        """检查示例模板中是否存在非空的真实/环境变量占位 API Key。"""
        providers = data.get("providers")
        if not isinstance(providers, dict):
            return False
        for item in providers.values():
            if isinstance(item, dict):
                key = str(item.get("api_key") or "").strip()
                if key:
                    return True
        return False

    def _find_usable_example(self, config_name: str) -> tuple[Optional[Path], Optional[Dict[str, Any]]]:
        """查找可用示例模板（若为内置服务商模板且不含任何有效 Key，则不屏蔽内置开箱预设）。"""
        filename = self._FILE_MAPPING.get(config_name, f"{config_name}.yaml")
        write_path = self._write_config_path(config_name)
        example_candidates = [
            write_path.with_name(f"{write_path.name}.example"),
            self.project_root / f"{filename}.example",
        ]
        seen: set[Path] = set()
        for example_path in example_candidates:
            resolved = example_path.resolve()
            if resolved in seen or not example_path.exists():
                continue
            seen.add(resolved)
            try:
                with open(example_path, "r", encoding="utf-8") as f:
                    example_data = yaml.safe_load(f) or {}
                if not isinstance(example_data, dict) or not example_data:
                    continue
                # 对内置服务商配置，若示例文件无任何有效 Key，则优先使用内置完整预设列表
                if config_name in self._FILE_MAPPING and not self._has_configured_provider_key(example_data):
                    continue
                return example_path, example_data
            except Exception as ex:
                logger.warning(f"读取示例配置文件失败: {example_path}, err={ex}")
        return None, None

    def describe_file(self, config_name: str) -> Dict[str, Any]:
        """返回指定配置文件路径、是否存在及当前来源元数据。"""
        read_path = self._read_config_path(config_name)
        if read_path.exists():
            return {
                "path": str(read_path),
                "exists": True,
                "source": "local",
            }
        example_path, _ = self._find_usable_example(config_name)
        if example_path is not None:
            return {
                "path": str(example_path),
                "exists": False,
                "source": "example",
            }
        return {
            "path": str(self._write_config_path(config_name)),
            "exists": False,
            "source": "default",
        }

    def load(self, config_name: str, default: Dict[str, Any]) -> Dict[str, Any]:
        path = self._read_config_path(config_name)
        if not path.exists():
            example_path, example_data = self._find_usable_example(config_name)
            if example_path is not None and example_data is not None:
                logger.info(f"配置文件未找到，已从示例模版加载初始结构: {example_path}")
                return example_data

            logger.debug(f"配置文件不存在，使用内置默认预设: {path}")
            return deepcopy(default)

        try:
            with open(path, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f) or {}
        except yaml.YAMLError as e:
            logger.error(f"配置文件 YAML 格式错误: {path}, error={e}")
            raise ValueError(f"配置文件格式错误: {path.name}\nYAML 解析错误: {e}") from e

        if not isinstance(data, dict):
            logger.warning(f"配置文件内容不是对象，回退默认值: {path}")
            return deepcopy(default)

        return data

    def save(self, config_name: str, config: Dict[str, Any]) -> None:
        path = self._write_config_path(config_name)
        atomic_write_yaml(path, config)


class SupabaseConfigStore(BaseConfigStore):
    """Supabase 表配置存储（可选模式）。"""

    def __init__(self):
        self.table_name = os.getenv(CONFIG_SUPABASE_TABLE_ENV, DEFAULT_CONFIG_SUPABASE_TABLE).strip() \
            or DEFAULT_CONFIG_SUPABASE_TABLE

    def _get_credentials(self) -> tuple[str, str]:
        from backend.utils import supabase_client
        url = (os.getenv("SUPABASE_URL") or getattr(supabase_client, "SUPABASE_URL", "") or "").strip().rstrip("/")
        key = (os.getenv("SUPABASE_KEY") or getattr(supabase_client, "SUPABASE_KEY", "") or "").strip()
        return url, key

    def describe_file(self, config_name: str) -> Dict[str, Any]:
        supabase_url, supabase_key = self._get_credentials()
        configured = bool(supabase_url and supabase_key)
        return {
            "path": f"supabase://{self.table_name}/{config_name}",
            "exists": configured,
            "source": "local" if configured else "default",
        }

    def _assert_credentials(self) -> tuple[str, str]:
        supabase_url, supabase_key = self._get_credentials()
        if not supabase_url or not supabase_key:
            raise ValueError(
                "Supabase 配置未就绪：请设置 SUPABASE_URL 和 SUPABASE_KEY，"
                "或将 CONFIG_STORAGE_MODE 切回 yaml"
            )
        return supabase_url, supabase_key

    def _request_headers(self, supabase_key: str, extra: Optional[Dict[str, str]] = None) -> Dict[str, str]:
        headers = {
            "apikey": supabase_key,
            "Authorization": f"Bearer {supabase_key}",
            "Content-Type": "application/json",
        }
        if extra:
            headers.update(extra)
        return headers

    def load(self, config_name: str, default: Dict[str, Any]) -> Dict[str, Any]:
        supabase_url, supabase_key = self._get_credentials()
        if not supabase_url or not supabase_key:
            logger.warning(
                "CONFIG_STORAGE_MODE=supabase 但未配置 SUPABASE_URL/SUPABASE_KEY，使用默认配置"
            )
            return deepcopy(default)

        key = quote(config_name, safe="")
        url = (
            f"{supabase_url}/rest/v1/{self.table_name}"
            f"?select=config_data&config_key=eq.{key}&limit=1"
        )

        try:
            response = requests.get(url, headers=self._request_headers(supabase_key), timeout=15)
            if response.status_code == 404:
                logger.warning(
                    f"Supabase 配置表不存在: {self.table_name}，回退默认配置（config={config_name}）"
                )
                return deepcopy(default)
            response.raise_for_status()
            rows = response.json()
        except Exception as e:
            logger.error(f"从 Supabase 读取配置失败: config={config_name}, error={e}")
            return deepcopy(default)

        if not isinstance(rows, list) or not rows:
            return deepcopy(default)

        config_data = rows[0].get("config_data")
        if not isinstance(config_data, dict):
            logger.warning(f"Supabase 配置数据格式异常，回退默认: config={config_name}")
            return deepcopy(default)
        return config_data

    def save(self, config_name: str, config: Dict[str, Any]) -> None:
        supabase_url, supabase_key = self._assert_credentials()
        url = f"{supabase_url}/rest/v1/{self.table_name}?on_conflict=config_key"
        payload = [{"config_key": config_name, "config_data": config}]
        headers = self._request_headers(
            supabase_key,
            extra={"Prefer": "resolution=merge-duplicates,return=representation"},
        )

        try:
            response = requests.post(url, headers=headers, json=payload, timeout=15)
            if response.status_code == 404:
                raise ValueError(
                    f"Supabase 配置表不存在: {self.table_name}。"
                    "请先执行迁移 SQL 创建 app_configs 表。"
                )
            response.raise_for_status()
        except Exception as e:
            raise ValueError(f"保存配置到 Supabase 失败: {e}") from e


_load_dotenv_file()


class Config:
    DEBUG = True
    HOST = "0.0.0.0"
    PORT = 12398
    CORS_ORIGINS = ["http://localhost:5173", "http://localhost:3000"]
    OUTPUT_DIR = "output"
    # 允许多张较大参考图上传（例如 5 * 20MB）并留有协议开销余量
    MAX_CONTENT_LENGTH = 512 * 1024 * 1024

    _configs: Dict[str, Any] = {}
    _store: Optional[BaseConfigStore] = None
    _store_mode: Optional[str] = None

    @classmethod
    def _normalize_storage_mode(cls, raw_mode: Optional[str]) -> str:
        mode = (raw_mode or DEFAULT_CONFIG_STORAGE_MODE).strip().lower()
        if mode in {"", "yaml", "file", "files"}:
            return CONFIG_STORAGE_YAML
        if mode in {"supabase", "postgres", "postgresql"}:
            return CONFIG_STORAGE_SUPABASE

        logger.warning(f"未知配置存储模式 '{raw_mode}'，已回退为 yaml")
        return CONFIG_STORAGE_YAML

    @classmethod
    def get_config_storage_mode(cls) -> str:
        return cls._normalize_storage_mode(os.getenv(CONFIG_STORAGE_MODE_ENV))

    @classmethod
    def _get_store(cls) -> BaseConfigStore:
        mode = cls.get_config_storage_mode()
        if cls._store and cls._store_mode == mode:
            return cls._store

        if mode == CONFIG_STORAGE_SUPABASE:
            cls._store = SupabaseConfigStore()
        else:
            cls._store = YamlConfigStore(_get_project_root())

        cls._store_mode = mode
        logger.info(f"配置存储模式: {mode} ({cls._store.describe()})")
        return cls._store

    @classmethod
    def load_raw_document(
        cls,
        config_name: str,
        default: Dict[str, Any],
    ) -> Dict[str, Any]:
        """直接从存储读取原始配置文档（不展开 ${ENV_VAR} 占位符），专供写回与合并操作使用。"""
        store = cls._get_store()
        raw_config = store.load(config_name, deepcopy(default))
        if not isinstance(raw_config, dict):
            logger.warning(f"原始配置文档格式异常，回退默认: {config_name}")
            return deepcopy(default)
        return deepcopy(raw_config)

    @classmethod
    def load_raw_text_providers_config(cls) -> Dict[str, Any]:
        """读取未展开环境变量的原始文本服务商配置。"""
        config = cls.load_raw_document("text_providers", cls._default_text_providers_config())
        if not isinstance(config.get("providers"), dict) or not config.get("providers"):
            defaults = cls._default_text_providers_config()
            config["providers"] = defaults["providers"]
            if not config.get("active_provider"):
                config["active_provider"] = defaults["active_provider"]
        config["active_provider"] = str(config.get("active_provider") or "").strip()
        return config

    @classmethod
    def load_raw_image_providers_config(cls) -> Dict[str, Any]:
        """读取未展开环境变量的原始图片服务商配置。"""
        config = cls.load_raw_document("image_providers", cls._default_image_providers_config())
        if not isinstance(config.get("providers"), dict) or not config.get("providers"):
            defaults = cls._default_image_providers_config()
            config["providers"] = defaults["providers"]
            if not config.get("active_provider"):
                config["active_provider"] = defaults["active_provider"]
        config["active_provider"] = str(config.get("active_provider") or "").strip()
        return config

    @classmethod
    def load_raw_search_providers_config(cls) -> Dict[str, Any]:
        """读取未展开环境变量的原始搜索服务商配置。"""
        config = cls.load_raw_document("search_providers", cls._default_search_providers_config())
        return cls._normalize_search_providers_config(config if isinstance(config, dict) else {})

    @classmethod
    def get_config_meta(cls) -> Dict[str, Any]:
        """返回只读本地配置与运行环境元数据，供前端设置页展示。"""
        from backend.middleware import is_auth_enabled

        storage_mode = cls.get_config_storage_mode()
        store = cls._get_store()
        project_root = _get_project_root()
        data_dir_env = (os.getenv("REDINK_DATA_DIR") or "").strip()
        data_dir = Path(data_dir_env) if data_dir_env else (project_root / "data")
        debug_raw = (os.getenv("REDINK_DEBUG") or "").strip().lower()
        debug_enabled = True if not debug_raw else debug_raw in {"1", "true", "yes", "on"}

        return {
            "storage_mode": storage_mode,
            "data_dir": str(data_dir),
            "env_file": str(resolve_env_file_path()),
            "files": {
                "text": store.describe_file("text_providers"),
                "image": store.describe_file("image_providers"),
                "search": store.describe_file("search_providers"),
            },
            "env_overrides": {
                "auth_enabled": is_auth_enabled(),
                "debug": debug_enabled,
                "redink_data_dir_set": bool(data_dir_env),
            },
        }

    @classmethod
    def _load_config_document(
        cls,
        cache_key: str,
        config_name: str,
        default: Dict[str, Any],
    ) -> Dict[str, Any]:
        if cache_key in cls._configs:
            return cls._configs[cache_key]

        store = cls._get_store()
        raw_config = store.load(config_name, deepcopy(default))
        resolved = _resolve_env_vars(raw_config)
        if not isinstance(resolved, dict):
            logger.warning(f"配置文档格式异常，回退默认: {config_name}")
            resolved = deepcopy(default)

        cls._configs[cache_key] = resolved
        return cls._configs[cache_key]

    @classmethod
    def _save_config_document(cls, cache_key: str, config_name: str, config: Dict[str, Any]) -> None:
        if not isinstance(config, dict):
            raise ValueError("配置对象必须是 JSON 对象")

        store = cls._get_store()
        store.save(config_name, deepcopy(config))

        # 清理缓存，保证后续读取到最新配置
        cls._configs.pop(cache_key, None)

    @classmethod
    def _default_text_providers_config(cls) -> Dict[str, Any]:
        """返回开箱即用的官方预设文本服务商列表（主流高性价比及常用模型）"""
        return {
            "active_provider": "deepseek",
            "providers": {
                "deepseek": {
                    "type": "openai_compatible",
                    "base_url": "https://api.deepseek.com",
                    "model": "deepseek-chat",
                    "endpoint_type": "/v1/chat/completions",
                    "temperature": 1.0,
                    "max_output_tokens": 8000,
                    "supports_images": False,
                    "api_key": "",
                },
                "qwen": {
                    "type": "openai_compatible",
                    "base_url": "https://dashscope.aliyuncs.com/compatible-mode",
                    "model": "qwen-turbo",
                    "endpoint_type": "/v1/chat/completions",
                    "temperature": 1.0,
                    "max_output_tokens": 8000,
                    "supports_images": True,
                    "api_key": "",
                },
                "zhipu": {
                    "type": "openai_compatible",
                    "base_url": "https://open.bigmodel.cn/api/paas",
                    "model": "glm-4-flash",
                    "endpoint_type": "/v4/chat/completions",
                    "temperature": 1.0,
                    "max_output_tokens": 8000,
                    "supports_images": False,
                    "api_key": "",
                },
                "ark_doubao": {
                    "type": "openai_compatible",
                    "base_url": "https://ark.cn-beijing.volces.com/api/v3",
                    "model": "ep-xxxxxx-xxxx",
                    "endpoint_type": "/chat/completions",
                    "temperature": 1.0,
                    "max_output_tokens": 8000,
                    "supports_images": True,
                    "api_key": "",
                },
                "moonshot": {
                    "type": "openai_compatible",
                    "base_url": "https://api.moonshot.cn",
                    "model": "moonshot-v1-8k",
                    "endpoint_type": "/v1/chat/completions",
                    "temperature": 1.0,
                    "max_output_tokens": 8000,
                    "supports_images": False,
                    "api_key": "",
                },
                "siliconflow": {
                    "type": "openai_compatible",
                    "base_url": "https://api.siliconflow.cn",
                    "model": "deepseek-ai/DeepSeek-V3",
                    "endpoint_type": "/v1/chat/completions",
                    "temperature": 1.0,
                    "max_output_tokens": 8000,
                    "supports_images": False,
                    "api_key": "",
                },
                "openai": {
                    "type": "openai_compatible",
                    "base_url": "https://api.openai.com",
                    "model": "gpt-4o-mini",
                    "endpoint_type": "/v1/chat/completions",
                    "temperature": 1.0,
                    "max_output_tokens": 8000,
                    "supports_images": True,
                    "api_key": "",
                },
                "google_gemini": {
                    "type": "google_gemini",
                    "model": "gemini-2.0-flash-exp",
                    "temperature": 1.0,
                    "max_output_tokens": 8000,
                    "supports_images": True,
                    "api_key": "",
                },
            },
        }

    @classmethod
    def _default_image_providers_config(cls) -> Dict[str, Any]:
        """返回开箱即用的官方预设图片生成服务商列表"""
        return {
            "active_provider": "siliconflow_flux",
            "providers": {
                "siliconflow_flux": {
                    "type": "image_api",
                    "base_url": "https://api.siliconflow.cn",
                    "model": "black-forest-labs/FLUX.1-schnell",
                    "endpoint_type": "/v1/images/generations",
                    "default_aspect_ratio": "3:4",
                    "image_size": "1024x1024",
                    "use_size_tag": False,
                    "high_concurrency": False,
                    "short_prompt": False,
                    "api_key": "",
                },
                "dashscope": {
                    "type": "dashscope",
                    "base_url": "https://dashscope.aliyuncs.com",
                    "model": "qwen-image-max",
                    "size": "1104*1472",
                    "use_style_transfer": False,
                    "prompt_extend": True,
                    "watermark": False,
                    "n": 1,
                    "api_key": "",
                },
                "ark_seedream": {
                    "type": "image_api",
                    "base_url": "https://ark.cn-beijing.volces.com/api/v3",
                    "model": "ep-xxxxxx-xxxx",
                    "endpoint_type": "/images/generations",
                    "default_aspect_ratio": "3:4",
                    "image_size": "2K",
                    "use_size_tag": False,
                    "high_concurrency": False,
                    "short_prompt": False,
                    "api_key": "",
                },
                "jimeng": {
                    "type": "image_api",
                    "base_url": "https://api.jimeng.jianying.com",
                    "model": "jimeng-2.0-pro",
                    "endpoint_type": "/v1/chat/completions",
                    "use_size_tag": False,
                    "high_concurrency": False,
                    "short_prompt": True,
                    "api_key": "",
                },
                "google_genai": {
                    "type": "google_genai",
                    "model": "imagen-3.0-generate-002",
                    "high_concurrency": False,
                    "api_key": "",
                },
            },
        }

    @classmethod
    def _default_provider_config(cls, default_provider: str) -> Dict[str, Any]:
        if default_provider in ("google_gemini", "text"):
            return cls._default_text_providers_config()
        if default_provider in ("google_genai", "image"):
            return cls._default_image_providers_config()
        return {"active_provider": default_provider, "providers": {}}

    @classmethod
    def load_image_providers_config(cls) -> Dict[str, Any]:
        config = cls._load_config_document(
            cache_key="image_providers",
            config_name="image_providers",
            default=cls._default_image_providers_config(),
        )
        if not isinstance(config.get("providers"), dict) or not config.get("providers"):
            defaults = cls._default_image_providers_config()
            config["providers"] = defaults["providers"]
            if not config.get("active_provider"):
                config["active_provider"] = defaults["active_provider"]
        config["active_provider"] = str(config.get("active_provider") or "").strip()
        return config

    @classmethod
    def save_image_providers_config(cls, config: Dict[str, Any]) -> None:
        cls._save_config_document("image_providers", "image_providers", config)

    @classmethod
    def load_text_providers_config(cls) -> Dict[str, Any]:
        config = cls._load_config_document(
            cache_key="text_providers",
            config_name="text_providers",
            default=cls._default_text_providers_config(),
        )
        if not isinstance(config.get("providers"), dict) or not config.get("providers"):
            defaults = cls._default_text_providers_config()
            config["providers"] = defaults["providers"]
            if not config.get("active_provider"):
                config["active_provider"] = defaults["active_provider"]
        config["active_provider"] = str(config.get("active_provider") or "").strip()
        return config

    @classmethod
    def save_text_providers_config(cls, config: Dict[str, Any]) -> None:
        cls._save_config_document("text_providers", "text_providers", config)

    @classmethod
    def _default_search_providers_config(cls) -> Dict[str, Any]:
        return {
            "active_provider": SEARCH_PROVIDER_BING,
            "auto_test_on_startup": DEFAULT_SEARCH_AUTO_TEST_ON_STARTUP,
            "max_results": DEFAULT_SEARCH_MAX_RESULTS,
            "timeout_seconds": DEFAULT_SEARCH_TIMEOUT_SECONDS,
            "providers": {
                SEARCH_PROVIDER_FIRECRAWL: {
                    "type": SEARCH_PROVIDER_FIRECRAWL,
                    "enabled": False,
                    "api_key": "",
                    "base_url": "",
                },
                SEARCH_PROVIDER_EXA: {
                    "type": SEARCH_PROVIDER_EXA,
                    "enabled": False,
                    "api_key": "",
                    "base_url": "",
                },
                SEARCH_PROVIDER_TAVILY: {
                    "type": SEARCH_PROVIDER_TAVILY,
                    "enabled": False,
                    "api_key": "",
                    "base_url": "",
                },
                SEARCH_PROVIDER_PERPLEXITY: {
                    "type": SEARCH_PROVIDER_PERPLEXITY,
                    "enabled": False,
                    "api_key": "",
                    "base_url": "",
                    "model": "sonar",
                },
                SEARCH_PROVIDER_BING: {
                    "type": SEARCH_PROVIDER_BING,
                    "enabled": True,
                    "api_key": "",
                    "base_url": "",
                },
            },
        }

    @classmethod
    def _normalize_search_provider_item(cls, provider_name: str, item: Any) -> Dict[str, Any]:
        normalized = item.copy() if isinstance(item, dict) else {}
        provider_type = str(normalized.get("type") or provider_name).strip().lower() or provider_name
        normalized["type"] = provider_type
        normalized["enabled"] = bool(normalized.get("enabled", False))
        normalized["api_key"] = (normalized.get("api_key") or "").strip()
        if provider_type == SEARCH_PROVIDER_BING:
            normalized["api_key"] = ""
        normalized["base_url"] = (normalized.get("base_url") or "").strip()
        if normalized.get("model") is not None:
            normalized["model"] = str(normalized.get("model") or "").strip()
        return normalized

    @staticmethod
    def _normalize_bounded_int(value: Any, default: int, minimum: int, maximum: int) -> int:
        try:
            parsed = int(value)
        except (TypeError, ValueError):
            parsed = default
        return max(minimum, min(maximum, parsed))

    @classmethod
    def _normalize_search_providers_config(cls, config: Dict[str, Any]) -> Dict[str, Any]:
        raw_providers = config.get("providers")
        providers: Dict[str, Any] = {}

        if isinstance(raw_providers, dict) and raw_providers:
            for name, provider_item in raw_providers.items():
                provider_name = str(name or "").strip()
                if not provider_name:
                    continue
                providers[provider_name] = cls._normalize_search_provider_item(provider_name, provider_item)
        else:
            providers = deepcopy(cls._default_search_providers_config()["providers"])

        # 保证默认搜索服务商都存在
        default_providers = cls._default_search_providers_config()["providers"]
        for provider_name, provider_item in default_providers.items():
            if provider_name not in providers:
                providers[provider_name] = cls._normalize_search_provider_item(provider_name, provider_item)

        active_provider = str(config.get("active_provider") or "").strip()
        if not active_provider or active_provider not in providers:
            active_provider = cls._resolve_active_provider(
                {"active_provider": active_provider, "providers": providers},
                SEARCH_PROVIDER_BING,
            )

        auto_test_on_startup = bool(config.get("auto_test_on_startup", DEFAULT_SEARCH_AUTO_TEST_ON_STARTUP))
        max_results = cls._normalize_bounded_int(
            config.get("max_results"),
            DEFAULT_SEARCH_MAX_RESULTS,
            MIN_SEARCH_MAX_RESULTS,
            MAX_SEARCH_MAX_RESULTS,
        )
        timeout_seconds = cls._normalize_bounded_int(
            config.get("timeout_seconds"),
            DEFAULT_SEARCH_TIMEOUT_SECONDS,
            MIN_SEARCH_TIMEOUT_SECONDS,
            MAX_SEARCH_TIMEOUT_SECONDS,
        )

        return {
            "active_provider": active_provider,
            "auto_test_on_startup": auto_test_on_startup,
            "max_results": max_results,
            "timeout_seconds": timeout_seconds,
            "providers": providers,
        }

    @classmethod
    def load_search_providers_config(cls) -> Dict[str, Any]:
        config = cls._load_config_document(
            cache_key="search_providers",
            config_name="search_providers",
            default=cls._default_search_providers_config(),
        )
        normalized = cls._normalize_search_providers_config(config if isinstance(config, dict) else {})
        cls._configs["search_providers"] = normalized
        return normalized

    @classmethod
    def save_search_providers_config(cls, config: Dict[str, Any]) -> None:
        normalized = cls._normalize_search_providers_config(config if isinstance(config, dict) else {})
        cls._save_config_document("search_providers", "search_providers", normalized)

    @classmethod
    def get_active_search_provider(cls) -> str:
        config = cls.load_search_providers_config()
        return cls._resolve_active_provider(config, SEARCH_PROVIDER_BING)

    @classmethod
    def get_search_provider_config(
        cls,
        provider_name: Optional[str] = None,
        require_enabled: bool = True,
    ) -> Dict[str, Any]:
        search_config = cls.load_search_providers_config()
        providers = search_config.get("providers") or {}
        if not providers:
            raise ValueError("未找到任何搜索服务商配置")

        requested_provider_name = provider_name
        provider_name = provider_name or cls.get_active_search_provider()
        if provider_name not in providers:
            available = ", ".join(providers.keys())
            raise ValueError(f"未找到搜索服务商配置: {provider_name}，可用: {available}")

        provider_config = providers[provider_name].copy()
        provider_type = (provider_config.get("type") or provider_name).strip().lower()
        provider_config["type"] = provider_type

        if require_enabled and not bool(provider_config.get("enabled", False)):
            # 未显式指定 provider 时，自动回退到默认 bing
            if requested_provider_name is None and provider_name != SEARCH_PROVIDER_BING:
                fallback = providers.get(SEARCH_PROVIDER_BING) or {}
                if bool(fallback.get("enabled", False)):
                    provider_name = SEARCH_PROVIDER_BING
                    provider_config = fallback.copy()
                    provider_type = (provider_config.get("type") or provider_name).strip().lower()
                    provider_config["type"] = provider_type
                else:
                    raise ValueError(f"搜索服务商 [{provider_name}] 未启用")
            else:
                raise ValueError(f"搜索服务商 [{provider_name}] 未启用")

        if require_enabled and not bool(provider_config.get("enabled", False)):
            raise ValueError(f"搜索服务商 [{provider_name}] 未启用")

        requires_api_key = {
            SEARCH_PROVIDER_EXA,
            SEARCH_PROVIDER_TAVILY,
            SEARCH_PROVIDER_PERPLEXITY,
        }
        if provider_type in requires_api_key and not (provider_config.get("api_key") or "").strip():
            # 未显式指定 provider 且当前激活服务未配置 Key 时，自动回退到默认 bing
            if requested_provider_name is None and provider_name != SEARCH_PROVIDER_BING:
                fallback = providers.get(SEARCH_PROVIDER_BING) or {}
                if bool(fallback.get("enabled", False)):
                    provider_name = SEARCH_PROVIDER_BING
                    provider_config = fallback.copy()
                    provider_type = (provider_config.get("type") or provider_name).strip().lower()
                    provider_config["type"] = provider_type
                else:
                    raise ValueError(f"搜索服务商 [{provider_name}] 未配置 API Key")
            else:
                raise ValueError(f"搜索服务商 [{provider_name}] 未配置 API Key")

        default_base_urls = {
            SEARCH_PROVIDER_FIRECRAWL: DEFAULT_FIRECRAWL_BASE_URL,
            SEARCH_PROVIDER_EXA: DEFAULT_EXA_BASE_URL,
            SEARCH_PROVIDER_TAVILY: DEFAULT_TAVILY_BASE_URL,
            SEARCH_PROVIDER_PERPLEXITY: DEFAULT_PERPLEXITY_BASE_URL,
            SEARCH_PROVIDER_BING: DEFAULT_BING_BASE_URL,
        }
        if not (provider_config.get("base_url") or "").strip():
            provider_config["base_url"] = default_base_urls.get(provider_type, "")

        provider_config["auto_test_on_startup"] = bool(
            search_config.get("auto_test_on_startup", DEFAULT_SEARCH_AUTO_TEST_ON_STARTUP)
        )
        provider_config["max_results"] = cls._normalize_bounded_int(
            search_config.get("max_results"),
            DEFAULT_SEARCH_MAX_RESULTS,
            MIN_SEARCH_MAX_RESULTS,
            MAX_SEARCH_MAX_RESULTS,
        )
        provider_config["timeout_seconds"] = cls._normalize_bounded_int(
            search_config.get("timeout_seconds"),
            DEFAULT_SEARCH_TIMEOUT_SECONDS,
            MIN_SEARCH_TIMEOUT_SECONDS,
            MAX_SEARCH_TIMEOUT_SECONDS,
        )

        return provider_config

    @classmethod
    def get_active_image_provider(cls) -> str:
        config = cls.load_image_providers_config()
        return cls._resolve_active_provider(config, "google_genai")

    @classmethod
    def get_active_text_provider(cls) -> str:
        config = cls.load_text_providers_config()
        return cls._resolve_active_provider(config, "google_gemini")

    @classmethod
    def _resolve_active_provider(cls, config: Dict[str, Any], default_provider: str) -> str:
        """解析当前激活服务商；无效时回退到第一个可用服务商。"""
        providers = config.get("providers", {}) or {}
        active_provider = (config.get("active_provider") or "").strip()

        if active_provider and active_provider in providers:
            return active_provider

        if providers:
            fallback = next(iter(providers.keys()))
            if active_provider:
                logger.warning(
                    f"active_provider='{active_provider}' 不存在，自动回退到可用服务商: {fallback}"
                )
            else:
                logger.warning(f"active_provider 为空，自动回退到可用服务商: {fallback}")
            return fallback

        return default_provider

    @classmethod
    def _get_provider_config(cls, config_type: str, provider_name: Optional[str] = None) -> Dict[str, Any]:
        """通用获取服务商配置"""
        if config_type == "image":
            config = cls.load_image_providers_config()
            provider_name = provider_name or cls.get_active_image_provider()
        else:
            config = cls.load_text_providers_config()
            provider_name = provider_name or cls.get_active_text_provider()

        providers = config.get("providers", {})
        if not providers:
            raise ValueError(f"未找到任何{config_type}生成服务商配置")

        if provider_name not in providers:
            available = ", ".join(providers.keys()) if providers else "无"
            raise ValueError(f"未找到{config_type}生成服务商配置: {provider_name}，可用: {available}")

        provider_config = providers[provider_name].copy()
        provider_type = str(provider_config.get("type") or provider_name).strip().lower()

        api_key = (provider_config.get("api_key") or "").strip()
        # 兼容 DASHSCOPE_API_KEY 环境变量兜底（YAML 未配置时生效）
        if (not api_key or _contains_unresolved_env_var(api_key)) and provider_type in {"dashscope", "dashscope_edit"}:
            fallback_dashscope_key = (os.getenv("DASHSCOPE_API_KEY") or "").strip()
            if fallback_dashscope_key:
                api_key = fallback_dashscope_key
                provider_config["api_key"] = api_key

        if not api_key or _contains_unresolved_env_var(api_key):
            raise ValueError(f"服务商 {provider_name} 未配置 API Key")

        base_url = provider_config.get("base_url")
        if provider_type in ["openai", "openai_compatible", "image_api"] and (
            not base_url or _contains_unresolved_env_var(base_url)
        ):
            raise ValueError(f"服务商 {provider_name} 类型为 {provider_type}，需要配置 base_url")

        return provider_config

    @classmethod
    def get_image_provider_config(cls, provider_name: str = None) -> Dict[str, Any]:
        return cls._get_provider_config("image", provider_name)

    @classmethod
    def get_text_provider_config(cls, provider_name: str = None) -> Dict[str, Any]:
        return cls._get_provider_config("text", provider_name)

    @classmethod
    def reload_config(cls):
        """重新加载配置（清除缓存并重新载入环境变量）"""
        logger.info("重新加载所有配置...")
        _load_dotenv_file()
        cls._configs.clear()
        cls._store = None
        cls._store_mode = None


Settings = Config


def get_settings():
    return Settings
