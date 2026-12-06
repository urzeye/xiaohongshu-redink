"""
pytest 配置和共享 fixtures
"""

import os
import shutil
import sys
import tempfile
from pathlib import Path

import pytest

# 添加项目根目录到 Python 路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _reset_backend_singletons(isolated_root: Path | None = None, isolated_data_dir: Path | None = None) -> None:
    """重置后端全局单例与缓存，避免测试间或测试与工作区相互污染。"""
    from backend.application.services import (
        concept_history_service,
        content_application_service,
        history_application_service,
        image_generation_application_service,
        image_job_application_service,
        outline_application_service,
        publish_application_service,
    )
    from backend.config.settings import Config
    from backend.infrastructure.persistence import reset_database_engine, reset_repository_singletons
    from backend.infrastructure.services import (
        account_manager as account_manager_module,
    )
    from backend.infrastructure.services import (
        concept_history,
        history,
        image,
    )
    from backend.utils import supabase_client

    Config._configs.clear()
    Config._store = None
    Config._store_mode = None

    image.reset_image_service()
    image_generation_application_service._image_generation_application_service = None
    image_job_application_service._image_job_application_service = None
    outline_application_service.reset_outline_application_service()
    content_application_service.reset_content_application_service()

    history._service_instance = None
    history_application_service._history_application_service = None
    concept_history._service_instance = None
    concept_history_service._concept_history_application_service = None
    publish_application_service._publish_application_service = None
    supabase_client._supabase_client = None

    reset_repository_singletons()
    reset_database_engine()

    if isolated_root is not None and isolated_data_dir is not None:
        xhs_dir = isolated_data_dir / "xiaohongshu"
        mgr = account_manager_module.account_manager
        mgr.project_root = isolated_root
        mgr.data_dir = xhs_dir
        mgr.accounts_dir = xhs_dir / "accounts"
        mgr.accounts_file = xhs_dir / "accounts.json"
        mgr.root_cookies_file = isolated_root / "cookies.json"
        mgr.data_cookies_file = xhs_dir / "cookies.json"
        mgr.backup_cookies_file = xhs_dir / "cookies_backup_adding.json"
        mgr.accounts_dir.mkdir(parents=True, exist_ok=True)


@pytest.fixture(autouse=True)
def isolate_test_workspace(tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch):
    """自动隔离每个用例的数据目录、配置写入目录、数据库与全局单例，防止污染工作区且不与用例 tmp_path 冲突。"""
    base_dir = tmp_path_factory.mktemp("redink_isolated")
    isolated_root = base_dir / "workspace"
    isolated_data = base_dir / "data"
    isolated_logs = base_dir / "logs"
    isolated_root.mkdir(parents=True, exist_ok=True)
    isolated_data.mkdir(parents=True, exist_ok=True)
    isolated_logs.mkdir(parents=True, exist_ok=True)

    monkeypatch.setenv("REDINK_DATA_DIR", str(isolated_data))
    monkeypatch.setenv("REDINK_LOGS_DIR", str(isolated_logs))
    monkeypatch.setenv("REDINK_DATABASE_URL", f"sqlite:///{(isolated_data / 'redink.db').as_posix()}")

    _reset_backend_singletons(isolated_root=isolated_root, isolated_data_dir=isolated_data)
    yield isolated_data
    _reset_backend_singletons(isolated_root=isolated_root, isolated_data_dir=isolated_data)


@pytest.fixture
def app():
    """创建测试用 Flask 应用"""
    from backend.app import create_app

    app = create_app()
    app.config["TESTING"] = True
    return app


@pytest.fixture
def client(app):
    """创建测试客户端"""
    return app.test_client()


@pytest.fixture
def temp_history_dir():
    """创建临时历史目录"""
    temp_dir = tempfile.mkdtemp()
    yield temp_dir
    shutil.rmtree(temp_dir, ignore_errors=True)


@pytest.fixture
def sample_pages():
    """示例页面数据"""
    return [
        {"index": 0, "type": "cover", "content": "测试封面内容"},
        {"index": 1, "type": "content", "content": "测试内容页1"},
        {"index": 2, "type": "content", "content": "测试内容页2"},
        {"index": 3, "type": "summary", "content": "测试总结页"},
    ]


@pytest.fixture
def sample_outline():
    """示例大纲数据"""
    return {
        "raw": "这是原始大纲文本",
        "pages": [
            {"index": 0, "type": "cover", "content": "封面：秋季穿搭指南"},
            {"index": 1, "type": "content", "content": "内容1：基础款搭配"},
            {"index": 2, "type": "summary", "content": "总结：穿搭要点"},
        ],
    }


@pytest.fixture
def sample_history_record():
    """示例历史记录"""
    return {
        "id": "test-record-001",
        "title": "测试记录标题",
        "status": "completed",
        "outline": {
            "raw": "原始大纲",
            "pages": [
                {"index": 0, "type": "cover", "content": "封面内容"}
            ],
        },
        "images": {
            "task_id": "task_12345678",
            "generated": ["0.png"],
        },
        "created_at": "2025-01-01T00:00:00",
        "updated_at": "2025-01-01T00:00:00",
    }
