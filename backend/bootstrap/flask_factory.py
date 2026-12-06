"""Flask 应用工厂与启动装配。"""

from __future__ import annotations

import logging
import os
from pathlib import Path
from urllib.parse import urlparse

from flask import Flask, request, send_from_directory

from backend.config import Config, get_config_service
from backend.infrastructure.persistence import init_database_schema, upgrade_database_schema
from backend.middleware import authenticate_request, is_auth_enabled
from backend.routes import register_routes

from .container import build_container
from .logging import configure_logging
from .settings import AppSettings
from .tracing import register_tracing


def _create_flask_app(settings: AppSettings, logger: logging.Logger) -> Flask:
    """根据运行环境创建 Flask 实例。"""
    if settings.serve_frontend:
        logger.info("[BOOT] 检测到前端构建产物，启用静态文件托管模式")
        return Flask(
            __name__,
            static_folder=str(settings.frontend_dist),
            static_url_path="",
        )

    logger.info("[BOOT] 开发模式，前端请单独启动")
    return Flask(__name__)


def _is_allowed_cors_origin(origin: str, configured_origins: list[str]) -> bool:
    """精确校验 CORS Origin，防止子串匹配绕过（如 https://localhost.evil.com）。"""
    if not origin:
        return False
    if origin in configured_origins:
        return True
    try:
        parsed = urlparse(origin)
        if parsed.scheme in {"http", "https"} and parsed.hostname in {"localhost", "127.0.0.1"}:
            return True
    except Exception:
        return False
    return False


def _configure_cors(app: Flask, settings: AppSettings, logger: logging.Logger) -> None:
    """配置 API 跨域。"""
    try:
        from flask_cors import CORS
    except Exception:
        logger.warning("[WARN] flask-cors 未安装，已跳过 CORS 配置")
        return

    allowed_headers = ["Content-Type", "Authorization", "X-Request-ID"]
    allowed_origin_patterns = [
        r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$",
    ]
    all_origins = list(dict.fromkeys(settings.cors_origins + allowed_origin_patterns))

    CORS(
        app,
        resources={
            r"/api/*": {
                "origins": all_origins,
                "methods": ["GET", "POST", "PUT", "DELETE", "OPTIONS", "PATCH"],
                "allow_headers": allowed_headers,
            },
            r"/output/*": {
                "origins": all_origins,
                "methods": ["GET", "OPTIONS"],
            },
        },
        supports_credentials=True,
    )

    @app.after_request
    def _add_cors_fallback(response):
        origin = request.headers.get("Origin")
        if origin and _is_allowed_cors_origin(origin, settings.cors_origins):
            if "Access-Control-Allow-Origin" not in response.headers:
                response.headers["Access-Control-Allow-Origin"] = origin
                response.headers["Access-Control-Allow-Credentials"] = "true"
                response.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, DELETE, OPTIONS, PATCH"
                response.headers["Access-Control-Allow-Headers"] = ", ".join(allowed_headers)
        return response


def _configure_auth_guard(app: Flask, logger: logging.Logger) -> None:
    """注册 API 鉴权前置拦截。"""
    if is_auth_enabled():
        logger.warning("[AUTH] 已启用 API 访问令牌认证（REDINK_AUTH_TOKEN）")
    else:
        logger.info("[AUTH] 未启用 API 访问令牌认证（REDINK_AUTH_TOKEN 未设置）")

    @app.before_request
    def _api_auth_guard():
        if not request.path.startswith("/api/"):
            return None
        # 健康检查保持公开，方便外部探活
        return authenticate_request(exempt_paths={"/api/health"})


def _configure_rate_limiter(app: Flask, settings: AppSettings, logger: logging.Logger) -> None:
    """初始化全局限流组件。"""
    try:
        from flask_limiter import Limiter
        from flask_limiter.util import get_remote_address

        limiter = Limiter(
            get_remote_address,
            app=app,
            default_limits=[settings.rate_limit],
            storage_uri=settings.rate_limit_storage_uri,
        )

        @limiter.request_filter
        def _rate_limit_exempt() -> bool:
            path = request.path or ""
            # 豁免健康检查、静态图片拉取、异步任务状态轮询，避免误伤前端正常请求
            if path == "/api/health":
                return True
            if path.startswith("/api/images/"):
                return True
            if request.method == "GET" and path.startswith("/api/image-jobs/"):
                return True
            return False

        app.extensions["limiter"] = limiter
        logger.info(f"[RATE] 已启用全局限流: {settings.rate_limit}")
    except Exception as exc:
        logger.warning(f"[WARN] 限流组件初始化失败，已跳过: {exc}")


def _register_output_route(app: Flask, output_dir: Path) -> None:
    """注册生成产物静态访问路由。"""

    @app.route("/output/<path:filename>")
    def _serve_output(filename):
        target = output_dir / filename
        if target.is_file():
            return send_from_directory(str(output_dir), filename)
        # 兼容回退：若在主输出目录不存在，尝试从项目根目录 output 目录加载
        proj_root = Path(os.getenv("REDINK_ROOT") or Path(__file__).resolve().parents[2])
        proj_output = proj_root / "output"
        if proj_output != output_dir and (proj_output / filename).is_file():
            return send_from_directory(str(proj_output), filename)
        return send_from_directory(str(output_dir), filename)


def _register_root_routes(app: Flask, settings: AppSettings) -> None:
    """注册根路由与前端回退路由。"""
    if settings.serve_frontend:
        static_folder = app.static_folder
        if not static_folder:
            raise RuntimeError("前端静态目录未配置，无法启用前端托管模式")

        @app.route("/")
        def _serve_index():
            return send_from_directory(static_folder, "index.html")

        @app.errorhandler(404)
        def _fallback(_error):
            if request.path.startswith("/api/") or request.path.startswith("/output/"):
                return {"success": False, "error": "Not found"}, 404
            return send_from_directory(static_folder, "index.html")

        return

    @app.route("/")
    def _index():
        return {
            "message": app.config.get("APP_MESSAGE", f"{settings.app_name} API"),
            "version": app.config.get("APP_VERSION", settings.app_version),
            "endpoints": {
                "health": "/api/health",
                "outline": "POST /api/outline",
                "image_jobs": "POST /api/image-jobs",
                "images": "GET /api/images/<filename>",
            },
        }


def _validate_config_on_startup(logger: logging.Logger) -> None:
    """启动时验证关键配置可用性。"""
    config_service = get_config_service()

    logger.info("[CONFIG] 检查配置存储...")
    try:
        storage_mode = config_service.get_config_storage_mode()
    except Exception:
        storage_mode = "yaml"
    logger.info(f"[CONFIG] 配置存储模式: {storage_mode}")

    try:
        text_config = config_service.load_text_providers_config()
        active = text_config.get("active_provider", "未设置")
        providers = list((text_config.get("providers") or {}).keys())
        logger.info(f"[CONFIG] 文本生成配置: 激活={active}, 可用服务商={providers}")
        if active in (text_config.get("providers") or {}):
            provider = text_config["providers"][active]
            if not provider.get("api_key"):
                logger.warning(f"[WARN] 文本服务商 [{active}] 未配置 API Key")
            else:
                logger.info(f"[CONFIG] 文本服务商 [{active}] API Key 已配置")
    except Exception as exc:
        logger.error(f"[ERROR] 读取文本配置失败: {exc}")

    try:
        image_config = config_service.load_image_providers_config()
        active = image_config.get("active_provider", "未设置")
        providers = list((image_config.get("providers") or {}).keys())
        logger.info(f"[CONFIG] 图片生成配置: 激活={active}, 可用服务商={providers}")
        if active in (image_config.get("providers") or {}):
            provider = image_config["providers"][active]
            if not provider.get("api_key"):
                logger.warning(f"[WARN] 图片服务商 [{active}] 未配置 API Key")
            else:
                logger.info(f"[CONFIG] 图片服务商 [{active}] API Key 已配置")
    except Exception as exc:
        logger.error(f"[ERROR] 读取图片配置失败: {exc}")

    logger.info("[CONFIG] 配置检查完成")


def _init_database_on_startup(logger: logging.Logger) -> None:
    """启动时执行数据库迁移（优先 Alembic）。"""
    try:
        upgrade_database_schema("head")
        logger.info("[DB] 数据库迁移完成（Alembic upgrade head）")
    except Exception as exc:
        logger.warning(f"[WARN] Alembic 迁移失败，回退 create_all 基线初始化: {exc}")
        try:
            init_database_schema()
            logger.info("[DB] 数据库基线初始化完成（SQLAlchemy create_all）")
        except Exception as fallback_exc:
            logger.warning(f"[WARN] 数据库基线初始化失败，已跳过: {fallback_exc}")


def create_app(settings: AppSettings | None = None) -> Flask:
    """创建并装配 Flask 应用。"""
    from .ssl_compat import ensure_ca_bundle
    ensure_ca_bundle()

    runtime_settings = settings or AppSettings.from_env()
    logger = configure_logging(runtime_settings)

    def _handle_uncaught_exception(exc_type, exc_value, exc_traceback):
        if issubclass(exc_type, KeyboardInterrupt):
            sys.__excepthook__(exc_type, exc_value, exc_traceback)
            return
        logger.critical("[FATAL] 未捕获异常导致退出", exc_info=(exc_type, exc_value, exc_traceback))

    import sys
    sys.excepthook = _handle_uncaught_exception

    logger.info(f"[BOOT] 正在启动 {runtime_settings.app_name} (xiaohongshu-redink)...")

    app = _create_flask_app(runtime_settings, logger)
    app.extensions["backend_container"] = build_container()

    app.config.from_object(Config)
    app.config.update(
        DEBUG=runtime_settings.debug,
        HOST=runtime_settings.host,
        PORT=runtime_settings.port,
        CORS_ORIGINS=runtime_settings.cors_origins,
        OUTPUT_DIR=str(runtime_settings.output_dir),
        APP_MESSAGE=f"{runtime_settings.app_name} API",
        APP_VERSION=runtime_settings.app_version,
    )

    _configure_cors(app, runtime_settings, logger)
    register_tracing(app)
    _configure_auth_guard(app, logger)
    _configure_rate_limiter(app, runtime_settings, logger)
    _init_database_on_startup(logger)
    try:
        from backend.infrastructure.persistence import get_image_job_repository

        recovered = get_image_job_repository().recover_stale_jobs()
        if recovered:
            logger.warning(f"[DB] 启动恢复了 {recovered} 个上次中断遗留的异步图片任务")
    except Exception as exc:
        logger.warning(f"[WARN] 启动恢复僵死异步任务跳过: {exc}")

    register_routes(app)
    _register_output_route(app, runtime_settings.output_dir)
    _validate_config_on_startup(logger)
    _register_root_routes(app, runtime_settings)

    return app
