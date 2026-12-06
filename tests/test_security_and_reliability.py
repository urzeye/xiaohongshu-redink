"""安全加固（路径穿越/CORS/SSRF）、发布关联历史、异步任务与底层可靠性测试。"""

from __future__ import annotations

import asyncio
import json
import time
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from backend.application.pipelines.concept_pipeline import ConceptPipeline
from backend.application.services.image_job_application_service import ImageJobApplicationService
from backend.bootstrap.flask_factory import _is_allowed_cors_origin, create_app
from backend.infrastructure.persistence import (
    get_engine,
    get_history_repository,
    get_image_job_repository,
    init_database_schema,
)
from backend.infrastructure.services.account_manager import XiaohongshuAccountManager
from backend.infrastructure.services.history import HistoryService
from backend.infrastructure.services.pipeline_service import PipelineService
from backend.infrastructure.services.search_service import _fetch_page_content, scrape_with_provider
from backend.knowledge import registry
from backend.routes.concept_routes import create_concept_blueprint
from backend.routes.history_routes import create_history_blueprint
from backend.routes.image_job_routes import create_image_job_blueprint
from backend.routes.image_routes import create_image_blueprint
from backend.routes.knowledge_routes import create_knowledge_blueprint
from backend.routes.publish_routes import create_publish_blueprint
from backend.utils.mcp_manager import MCPManager
from backend.utils.supabase_client import SupabaseRestClient
from flask import Flask
from sqlalchemy import text


def test_path_traversal_blocked_across_all_endpoints(isolate_test_workspace: Path):
    """验证 6 处高危路径穿越入口全部被拦截返回 400 或抛出 ValueError。"""
    app = Flask(__name__)
    app.register_blueprint(create_concept_blueprint(), url_prefix="/api/concept")
    app.register_blueprint(create_knowledge_blueprint(), url_prefix="/api/knowledge")
    app.register_blueprint(create_image_routes_bp := create_image_blueprint(), url_prefix="/api")
    app.register_blueprint(create_image_job_blueprint(), url_prefix="/api")
    app.register_blueprint(create_history_blueprint(), url_prefix="/api")
    assert create_image_routes_bp is not None
    client = app.test_client()

    # 1. /api/concept/generate* 拒绝自定义 output_dir 与非法 task_id
    r1 = client.post("/api/concept/generate", json={"designs": [], "output_dir": "/tmp/evil"})
    assert r1.status_code == 400
    r2 = client.post("/api/concept/generate/stream", json={"designs": [], "output_dir": "../../etc"})
    assert r2.status_code == 400
    r3 = client.post("/api/concept/generate", json={"designs": [], "task_id": "../escape"})
    assert r3.status_code == 400

    # 2. /api/knowledge/frameworks 拦截 ../ 名称，registry.add_framework 同样拦截
    r4 = client.post("/api/knowledge/frameworks", json={"name": "../../../tmp/pwn"})
    assert r4.status_code == 400
    with pytest.raises(ValueError):
        registry.add_framework("../pwn", {"name": "x"}, persist=True)

    # 3. /api/image-jobs 拦截非法 task_id / record_id
    r5 = client.post(
        "/api/image-jobs",
        json={"pages": [{"index": 0, "type": "cover", "content": "x"}], "task_id": "../evil"},
    )
    assert r5.status_code == 400

    # 4. /api/retry-failed、/api/regenerate、/api/task/<task_id> 拦截非法 task_id
    r6 = client.post(
        "/api/retry-failed",
        json={"task_id": "../evil", "pages": [{"index": 0, "type": "cover", "content": "x"}]},
    )
    assert r6.status_code == 400
    r7 = client.post(
        "/api/regenerate",
        json={"task_id": "../evil", "page": {"index": 0, "type": "cover", "content": "x"}},
    )
    assert r7.status_code == 400

    # 5. HistoryService 拦截非法 record_id 且删除时绝不删除 history_dir 外目录
    outside_dir = isolate_test_workspace / "victim_dir"
    outside_dir.mkdir(parents=True, exist_ok=True)
    (outside_dir / "keep.txt").write_text("safe", encoding="utf-8")

    history_svc = HistoryService()
    with pytest.raises(ValueError):
        history_svc.get_record("../escape")

    # 构造一条被篡改 task_id 的历史记录，删除时不能删除外部目录
    rec_id = history_svc.create_record("测试", {"pages": []})
    rec_path = Path(history_svc._get_record_path(rec_id))
    rec_data = json.loads(rec_path.read_text(encoding="utf-8"))
    rec_data["images"]["task_id"] = "../victim_dir"
    rec_path.write_text(json.dumps(rec_data), encoding="utf-8")

    assert history_svc.delete_record(rec_id) is True
    assert (outside_dir / "keep.txt").exists()

    # 6. /api/history/scan/<task_id> 和 /api/history/<record_id> 拦截非法片段
    r8 = client.get("/api/history/..evil")
    assert r8.status_code == 400


def test_cors_exact_hostname_and_output_route_no_name_error(monkeypatch: pytest.MonkeyPatch):
    """CORS 拦截 localhost.evil.com 绕过；/output/<missing> 不抛 NameError。"""
    assert _is_allowed_cors_origin("http://localhost:5173", []) is True
    assert _is_allowed_cors_origin("http://127.0.0.1:12398", []) is True
    assert _is_allowed_cors_origin("https://localhost.evil.com", []) is False
    assert _is_allowed_cors_origin("https://127.0.0.1.attacker.io", []) is False

    monkeypatch.setenv("REDINK_AUTH_TOKEN", "")
    app = create_app()
    app.config["TESTING"] = True
    client = app.test_client()

    bad_origin = client.get("/api/health", headers={"Origin": "https://localhost.evil.com"})
    assert bad_origin.status_code == 200
    assert bad_origin.headers.get("Access-Control-Allow-Origin") != "https://localhost.evil.com"

    good_origin = client.get("/api/health", headers={"Origin": "http://localhost:5173"})
    assert good_origin.status_code == 200
    assert good_origin.headers.get("Access-Control-Allow-Origin") == "http://localhost:5173"
    assert "*" not in (good_origin.headers.get("Access-Control-Allow-Headers") or "")

    # /output/<missing> 以前缺 import os 会 500 NameError，现在正常返回 404
    out_res = client.get("/output/nonexistent_test_file.png")
    assert out_res.status_code == 404


def test_output_missing_returns_404_even_when_frontend_dist_exists(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    """存在 frontend/dist 生产托管模式时，缺失的 /output/* 也必须返回 404 而非 SPA index.html。"""
    from dataclasses import replace

    from backend.bootstrap.settings import AppSettings

    monkeypatch.setenv("REDINK_AUTH_TOKEN", "")
    fake_dist = tmp_path / "dist"
    fake_dist.mkdir(parents=True, exist_ok=True)
    (fake_dist / "index.html").write_text("<html><body>RedInk SPA</body></html>", encoding="utf-8")

    runtime_settings = replace(AppSettings.from_env(), frontend_dist=fake_dist)
    assert runtime_settings.serve_frontend is True

    app = create_app(settings=runtime_settings)
    app.config["TESTING"] = True
    client = app.test_client()

    # 缺失产物应返回真实 404 JSON，不回退到 index.html
    missing_output = client.get("/output/nonexistent_test_file.png")
    assert missing_output.status_code == 404
    assert missing_output.get_json() == {"success": False, "error": "Not found"}

    # 普通前端路由仍正常回退到 SPA index.html
    spa_route = client.get("/settings")
    assert spa_route.status_code == 200
    assert b"RedInk SPA" in spa_route.data


def test_publish_auto_attaches_history_record_for_local_and_database_modes(
    isolate_test_workspace: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    """发布成功后应正确使用 account_manager 单例(dict) 自动写入历史发布记录，且 database 模式也支持。"""
    monkeypatch.setenv("HISTORY_STORAGE_MODE", "local")
    history_svc = HistoryService()
    record_id = history_svc.create_record("测试发布文章", {"pages": [{"index": 0, "type": "cover", "content": "c"}]})

    fake_publish_app_svc = MagicMock()
    fake_publish_app_svc.publish.return_value = {
        "success": True,
        "post_url": "https://www.xiaohongshu.com/explore/abc123",
    }

    from backend.infrastructure.services import account_manager as acc_mod
    from backend.routes import publish_routes

    monkeypatch.setattr(publish_routes, "publish_application_service", fake_publish_app_svc)
    monkeypatch.setattr(
        acc_mod.account_manager,
        "get_active_account",
        lambda: {"id": "acc_001", "username": "小红书测试号", "alias": "主运营号"},
    )

    app = Flask(__name__)
    app.register_blueprint(create_publish_blueprint(), url_prefix="/api")
    client = app.test_client()

    resp = client.post(
        "/api/publish/xiaohongshu",
        json={
            "title": "标题",
            "content": "正文",
            "images": ["/api/images/t1/0.png"],
            "record_id": record_id,
        },
    )
    assert resp.status_code == 200
    detail = history_svc.get_record(record_id)
    assert detail is not None
    assert detail["publish_info"]["is_published"] is True
    assert detail["publish_info"]["records"][0]["account_id"] == "acc_001"
    assert detail["publish_info"]["records"][0]["account_name"] == "小红书测试号"
    assert detail["publish_info"]["records"][0]["account_alias"] == "主运营号"

    # 验证 database 模式同样实现 add_publish_record
    init_database_schema()
    db_repo = get_history_repository()
    db_rec_id = db_repo.create_record("数据库模式文章", {"pages": []})
    assert db_repo.add_publish_record(
        db_rec_id,
        account_id="acc_db",
        account_name="DB号",
        account_alias="副号",
        post_url="https://example.com/p/1",
    ) is True
    db_detail = db_repo.get_record(db_rec_id)
    assert db_detail is not None
    assert db_detail["publish_info"]["is_published"] is True
    assert db_detail["publish_info"]["records"][0]["account_id"] == "acc_db"


def test_sqlite_wal_and_image_job_auto_task_id_and_stale_recovery(isolate_test_workspace: Path):
    """验证 SQLite WAL/FK 开启、create_job 未传 task_id 时同步历史、启动恢复僵死任务。"""
    init_database_schema()
    engine = get_engine()
    with engine.connect() as conn:
        journal_mode = conn.execute(text("PRAGMA journal_mode;")).scalar()
        fk_enabled = conn.execute(text("PRAGMA foreign_keys;")).scalar()
    assert str(journal_mode).lower() == "wal"
    assert int(fk_enabled or 0) == 1

    # 恢复僵死 queued/running 任务
    repo = get_image_job_repository()
    stale_id = repo.create_job({"pages": [{"index": 0, "type": "cover", "content": "a"}]}, status="running")
    recovered = repo.recover_stale_jobs()
    assert recovered == 1
    stale_job = repo.get_job(stale_id)
    assert stale_job is not None
    assert stale_job["status"] == "failed"
    assert "重启" in (stale_job.get("error") or "")

    # 未传 task_id 时 create_job 提前生成 task_id 并自动回写历史记录
    history_svc = HistoryService()
    rec_id = history_svc.create_record("无task_id任务", {"pages": [{"index": 0, "type": "cover", "content": "c"}]})

    class _FakeGenSvc:
        def generate_images(self, pages, task_id=None, **kwargs):
            assert task_id is not None and task_id.startswith("task_")
            yield {"event": "complete", "data": {"index": 0, "image_url": f"/api/images/{task_id}/0.png"}}
            yield {"event": "finish", "data": {"task_id": task_id, "success": True}}

    job_svc = ImageJobApplicationService(_FakeGenSvc(), repo)
    job_id = job_svc.create_job(
        pages=[{"index": 0, "type": "cover", "content": "c"}],
        task_id=None,
        record_id=rec_id,
    )
    deadline = time.time() + 5
    final = None
    while time.time() < deadline:
        final = job_svc.get_job(job_id)
        if final and final["status"] in {"success", "failed"}:
            break
        time.sleep(0.05)

    assert final is not None and final["status"] == "success"
    assert final["task_id"] and final["task_id"].startswith("task_")
    updated_rec = history_svc.get_record(rec_id)
    assert updated_rec is not None
    assert updated_rec["status"] == "completed"
    assert updated_rec["images"]["task_id"] == final["task_id"]


def test_supabase_rest_client_interface_and_url_encoding():
    """SupabaseRestClient 应支持 insert().execute().data、URL 编码与 timeout。"""
    client = SupabaseRestClient("https://sb.example.com", "anon-key")
    with patch("requests.post") as mock_post, patch("requests.get") as mock_get:
        post_resp = MagicMock()
        post_resp.content = b'[{"id": "1"}]'
        post_resp.json.return_value = [{"id": "1"}]
        mock_post.return_value = post_resp

        res = client.table("history_records").insert({"title": "t"}).execute()
        assert res.data == [{"id": "1"}]
        assert mock_post.call_args[1]["timeout"] == 30

        get_resp = MagicMock()
        get_resp.content = b'[{"id": "1"}]'
        get_resp.json.return_value = [{"id": "1"}]
        mock_get.return_value = get_resp

        qres = client.table("history_records").select("*").eq("id", "a&status=eq.hacked").execute()
        assert qres.data == [{"id": "1"}]
        called_url = mock_get.call_args[0][0]
        assert "a%26status%3Deq.hacked" in called_url
        assert mock_get.call_args[1]["timeout"] == 30


def test_search_ssrf_and_size_limit():
    """搜索抓取应拦截内网/回环 IP 与超过 5MB 的响应体。"""
    for blocked in (
        "http://127.0.0.1:8080/secret",
        "http://localhost/admin",
        "http://10.0.0.1/internal",
        "http://169.254.169.254/latest/meta-data/",
    ):
        res = scrape_with_provider(blocked, {"type": "bing"})
        assert res["success"] is False
        assert "禁止" in res["error"]

    # 流式限流超过 5MB 抛异常
    big_resp = MagicMock()
    big_resp.status_code = 200
    big_resp.headers = {"Content-Type": "text/html"}
    big_resp.iter_content.return_value = [b"x" * (1024 * 1024)] * 6
    with patch("backend.infrastructure.services.search_service.validate_public_http_url", return_value="https://example.com"):
        with patch("requests.get", return_value=big_resp):
            with pytest.raises(ValueError, match="5MB"):
                _fetch_page_content("https://example.com")


def test_account_manager_restores_backup_on_qr_failure_and_mcp_port(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """扫码失败自动恢复备份 cookies.json；MCPManager 按 XHS_MCP_URL 解析监听端口。"""
    project_root = tmp_path / "proj"
    data_dir = tmp_path / "xhs"
    project_root.mkdir()
    data_dir.mkdir()
    orig_cookies = {
        "version": 2,
        "cookies": [{"name": "web_session", "value": "original_valid_sess", "domain": ".xiaohongshu.com"}],
    }
    (data_dir / "cookies.json").write_text(json.dumps(orig_cookies), encoding="utf-8")
    (project_root / "cookies.json").write_text(json.dumps(orig_cookies), encoding="utf-8")

    with patch("backend.infrastructure.services.account_manager.mcp_manager") as mock_mcp:
        mock_mcp.is_running.return_value = True
        mock_mcp.restart.return_value = True
        mock_mcp.call_tool = AsyncMock(return_value={"success": False, "error": "二维码接口失败"})

        with patch.object(
            XiaohongshuAccountManager,
            "fetch_personal_info",
            return_value={"success": True, "name": "原号", "red_num": "100"},
        ):
            mgr = XiaohongshuAccountManager(project_root=project_root, data_dir=data_dir)
            result = asyncio.run(mgr.start_add_account())

        assert result["success"] is False
        restored = mgr.read_active_cookies()
        assert restored is not None
        assert any(c.get("value") == "original_valid_sess" for c in restored.get("cookies", []))

    # MCPManager 读取 XHS_MCP_URL 端口
    monkeypatch.setenv("XHS_MCP_URL", "http://127.0.0.1:19876")
    mcp_mgr = MCPManager()
    assert mcp_mgr._resolve_listen_port() == 19876


def test_concept_pipeline_collects_generate_results_and_pipeline_service_cleans_up(
    isolate_test_workspace: Path,
):
    """ConceptPipeline 应收集 generate_results 并尊重 REDINK_DATA_DIR；PipelineService 异常退出必清理活跃记录。"""
    pipeline = ConceptPipeline(config={})
    mock_analyze = MagicMock()
    mock_analyze.name = "concept_analyze"
    mock_analyze.run.return_value = MagicMock(success=True, data={"main_theme": "主题", "key_concepts": []})
    mock_map = MagicMock()
    mock_map.name = "concept_map"
    mock_map.run.return_value = MagicMock(success=True, data={"mappings": []})
    mock_design = MagicMock()
    mock_design.name = "concept_design"
    mock_design.run.return_value = MagicMock(success=True, data={"designs": [{"title": "c1", "prompt": "p1"}]})

    from backend.application.skills.concept.generate import ConceptGenerateSkill

    mock_gen = MagicMock(spec=ConceptGenerateSkill)
    mock_gen.name = "concept_generate"
    mock_gen.run_stream.return_value = iter(
        [
            {"type": "start", "total": 1},
            {"type": "result", "index": 1, "title": "c1", "success": True, "output_path": "output/concepts/t/01.png"},
            {"type": "complete", "total": 1, "success_count": 1},
        ]
    )

    pipeline.build_skills = lambda: [mock_analyze, mock_map, mock_design, mock_gen]
    events = list(pipeline.run_stream({"article": "测试文章", "task_id": "concept_ok"}))
    complete_event = next(e for e in events if e.event == "complete")
    assert len(complete_event.result["images"]) == 1
    assert complete_event.result["images"][0]["output_path"] == "output/concepts/t/01.png"

    # 输出目录遵循 REDINK_DATA_DIR
    gen_input = mock_gen.run_stream.call_args[0][0]
    assert str(isolate_test_workspace) in gen_input.output_dir

    # PipelineService 客户端提前关闭生成器时，finally 必清理 _active_pipelines
    ps = PipelineService()

    class _FakePipe:
        def run_stream(self, _inp, _ctx=None):
            from backend.application.core.base_pipeline import PipelineEvent

            yield PipelineEvent(event="start", metadata={"run_id": "run_cleanup_test"})
            yield PipelineEvent(event="progress", step=1)

    ps.create_pipeline = lambda *_args, **_kwargs: _FakePipe()
    gen_stream = ps.run_pipeline_stream("redbook", {"topic": "x"})
    first = next(gen_stream)
    assert first.event == "start"
    assert "run_cleanup_test" in ps._active_pipelines
    gen_stream.close()
    assert "run_cleanup_test" not in ps._active_pipelines
