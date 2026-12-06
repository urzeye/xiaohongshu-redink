"""
概念可视化 API 路由

提供概念图生成的各步骤独立 API：
- POST /api/concept/analyze     分析文章提取概念
- POST /api/concept/map         映射概念到理论框架
- POST /api/concept/design      生成可视化设计方案
- POST /api/concept/generate    生成概念图图像
- POST /api/concept/run         完整流水线执行
- POST /api/concept/run/stream  完整流水线流式执行（SSE）
"""

import json
import logging
import uuid
from flask import Blueprint, request, Response, stream_with_context

from backend.application.services import (
    get_concept_history_application_service,
    get_provider_config_service,
)
from backend.interfaces.http import json_response
from backend.utils.path_safety import get_concepts_output_dir, validate_safe_id
from backend.application.skills.concept import (
    ConceptAnalyzeSkill,
    ConceptMapSkill,
    ConceptDesignSkill,
    ConceptGenerateSkill
)
from backend.application.skills.concept.analyze import AnalyzeInput
from backend.application.skills.concept.map_framework import MapInput
from backend.application.skills.concept.design import DesignInput
from backend.application.skills.concept.generate import GenerateInput
from backend.application.pipelines import ConceptPipeline

logger = logging.getLogger(__name__)
provider_config_service = None
concept_history_app_service = None


def _get_provider_configs():
    """获取服务商配置"""
    svc = provider_config_service or get_provider_config_service()
    return svc.build_provider_bundle(logger=logger, swallow_errors=True)


def _get_concept_history_service():
    """延迟获取概念历史服务，确保测试隔离和热重载生效。"""
    return concept_history_app_service or get_concept_history_application_service()


def _resolve_concept_generate_output_dir(data: dict) -> tuple[str, str]:
    """禁止接收任意 output_dir，统一按校验后的 task_id 推导安全输出目录。"""
    if "output_dir" in data and data.get("output_dir") is not None:
        raise ValueError("不支持自定义 output_dir 参数，请使用 task_id")
    raw_task_id = data.get("task_id")
    if raw_task_id is None or not str(raw_task_id).strip():
        task_id = f"concept_{uuid.uuid4().hex[:8]}"
    else:
        task_id = validate_safe_id(str(raw_task_id), "task_id")
    return task_id, str(get_concepts_output_dir(task_id))


def create_concept_blueprint():
    """创建概念可视化蓝图"""
    bp = Blueprint('concept', __name__, url_prefix='/concept')

    @bp.route('/analyze', methods=['POST'])
    def analyze():
        """
        分析文章提取概念

        Request:
        {
            "article": "文章内容或文件路径",
            "max_concepts": 8  // 可选
        }

        Response:
        {
            "success": true,
            "data": {
                "main_theme": "主题",
                "key_concepts": [...],
                "relationships": [...]
            }
        }
        """
        try:
            data = request.get_json()
            if not data:
                return json_response({"success": False, "error": "请求体不能为空"}, 400)

            article = data.get('article', '')
            if not article:
                return json_response({"success": False, "error": "缺少文章内容"}, 400)

            max_concepts = data.get('max_concepts', 8)

            config = _get_provider_configs()
            skill = ConceptAnalyzeSkill(config=config)
            result = skill.run(AnalyzeInput(article=article, max_concepts=max_concepts))

            return json_response({
                "success": result.success,
                "data": result.data,
                "message": result.message,
                "error": result.error
            }, 200)

        except Exception as e:
            logger.exception(f"分析失败: {e}")
            return json_response({"success": False, "error": str(e)}, 500)

    @bp.route('/map', methods=['POST'])
    def map_framework():
        """
        映射概念到理论框架

        Request:
        {
            "concepts": [...] // analyze 的结果或概念列表
        }

        Response:
        {
            "success": true,
            "data": {
                "mappings": [...]
            }
        }
        """
        try:
            data = request.get_json()
            if not data:
                return json_response({"success": False, "error": "请求体不能为空"}, 400)

            concepts = data.get('concepts', data)

            config = _get_provider_configs()
            skill = ConceptMapSkill(config=config)
            result = skill.run(MapInput(concepts=concepts))

            return json_response({
                "success": result.success,
                "data": result.data,
                "message": result.message,
                "error": result.error
            }, 200)

        except Exception as e:
            logger.exception(f"映射失败: {e}")
            return json_response({"success": False, "error": str(e)}, 500)

    @bp.route('/design', methods=['POST'])
    def design():
        """
        生成可视化设计方案

        Request:
        {
            "mappings": [...], // map 的结果
            "style": "blueprint"  // 可选：视觉风格
        }

        Response:
        {
            "success": true,
            "data": {
                "designs": [...]
            }
        }
        """
        try:
            data = request.get_json()
            if not data:
                return json_response({"success": False, "error": "请求体不能为空"}, 400)

            mappings = data.get('mappings', data)
            style = data.get('style', 'blueprint')

            config = _get_provider_configs()
            skill = ConceptDesignSkill(config=config, style=style)
            result = skill.run(DesignInput(mappings=mappings, style=style))

            return json_response({
                "success": result.success,
                "data": result.data,
                "message": result.message,
                "error": result.error
            }, 200)

        except Exception as e:
            logger.exception(f"设计失败: {e}")
            return json_response({"success": False, "error": str(e)}, 500)

    @bp.route('/generate', methods=['POST'])
    def generate():
        """
        生成概念图图像

        Request:
        {
            "designs": [...],  // design 的结果
            "style": "blueprint",  // 可选
            "output_dir": "output/concepts/xxx"  // 可选
        }

        Response:
        {
            "success": true,
            "data": {
                "results": [...],
                "total": 5,
                "success_count": 5
            }
        }
        """
        try:
            data = request.get_json(silent=True)
            if not isinstance(data, dict) or not data:
                return json_response({"success": False, "error": "请求体不能为空"}, 400)

            designs = data.get('designs', data)
            style = data.get('style', 'blueprint')
            task_id, output_dir = _resolve_concept_generate_output_dir(data)

            config = _get_provider_configs()
            skill = ConceptGenerateSkill(config=config, style=style)
            result = skill.run(GenerateInput(
                designs=designs,
                style=style,
                output_dir=output_dir
            ))

            return json_response({
                "success": result.success,
                "task_id": task_id,
                "data": result.data,
                "message": result.message,
                "error": result.error
            }, 200)

        except ValueError as e:
            return json_response({"success": False, "error": str(e)}, 400)
        except Exception as e:
            logger.exception(f"生成失败: {e}")
            return json_response({"success": False, "error": str(e)}, 500)

    @bp.route('/generate/stream', methods=['POST'])
    def generate_stream():
        """
        流式生成概念图图像（SSE）

        Request: 同 /generate

        Response: Server-Sent Events
        """
        try:
            data = request.get_json(silent=True)
            if not isinstance(data, dict) or not data:
                return json_response({"success": False, "error": "请求体不能为空"}, 400)

            designs = data.get('designs', data)
            style = data.get('style', 'blueprint')
            _task_id, output_dir = _resolve_concept_generate_output_dir(data)

            def generate_events():
                config = _get_provider_configs()
                skill = ConceptGenerateSkill(config=config, style=style)

                try:
                    for event in skill.run_stream(GenerateInput(
                        designs=designs,
                        style=style,
                        output_dir=output_dir
                    )):
                        event_type = event.get('type', 'progress')
                        event_data = json.dumps(event, ensure_ascii=False)
                        yield f"event: {event_type}\ndata: {event_data}\n\n"
                except Exception as e:
                    logger.exception(f"流式生成异常: {e}")
                    error_data = json.dumps({
                        "type": "error",
                        "error": str(e)
                    }, ensure_ascii=False)
                    yield f"event: error\ndata: {error_data}\n\n"

            return Response(
                stream_with_context(generate_events()),
                mimetype='text/event-stream',
                headers={
                    'Cache-Control': 'no-cache',
                    'Connection': 'keep-alive',
                    'X-Accel-Buffering': 'no',
                }
            )

        except ValueError as e:
            return json_response({"success": False, "error": str(e)}, 400)
        except Exception as e:
            logger.exception(f"初始化失败: {e}")
            return json_response({"success": False, "error": str(e)}, 500)

    @bp.route('/run', methods=['POST'])
    def run_pipeline():
        """
        执行完整概念图流水线

        Request:
        {
            "article": "文章内容",
            "style": "blueprint",  // 可选
            "config": {
                "skip_generate": false,  // 可选
                "max_concepts": 8  // 可选
            }
        }

        Response:
        {
            "success": true,
            "data": {
                "task_id": "xxx",
                "main_theme": "...",
                "concepts": [...],
                "mappings": [...],
                "designs": [...],
                "images": [...]
            }
        }
        """
        try:
            data = request.get_json()
            if not data:
                return json_response({"success": False, "error": "请求体不能为空"}, 400)

            config = _get_provider_configs()
            config['style'] = data.get('style', 'blueprint')
            if data.get('config'):
                config['pipeline'] = data['config']

            pipeline = ConceptPipeline(config=config)
            result = pipeline.run({
                'article': data.get('article', ''),
                'style': data.get('style', 'blueprint'),
                'config': data.get('config', {})
            })

            return json_response({
                "success": result.success,
                "data": result.data,
                "message": result.message,
                "error": result.error
            }, 200)

        except Exception as e:
            logger.exception(f"流水线执行失败: {e}")
            return json_response({"success": False, "error": str(e)}, 500)

    @bp.route('/run/stream', methods=['POST'])
    def run_pipeline_stream():
        """
        流式执行完整概念图流水线（SSE）

        Request: 同 /run

        Response: Server-Sent Events
        """
        try:
            data = request.get_json()
            if not data:
                return json_response({"success": False, "error": "请求体不能为空"}, 400)

            def generate_events():
                config = _get_provider_configs()
                config['style'] = data.get('style', 'blueprint')
                if data.get('config'):
                    config['pipeline'] = data['config']

                pipeline = ConceptPipeline(config=config)

                try:
                    for event in pipeline.run_stream({
                        'article': data.get('article', ''),
                        'style': data.get('style', 'blueprint'),
                        'config': data.get('config', {})
                    }):
                        event_dict = event.to_dict()
                        event_type = event_dict.get('event', 'message')
                        event_data = json.dumps(event_dict, ensure_ascii=False)
                        yield f"event: {event_type}\ndata: {event_data}\n\n"
                except Exception as e:
                    logger.exception(f"流水线流式执行异常: {e}")
                    error_data = json.dumps({
                        "event": "error",
                        "error": str(e)
                    }, ensure_ascii=False)
                    yield f"event: error\ndata: {error_data}\n\n"

            return Response(
                stream_with_context(generate_events()),
                mimetype='text/event-stream',
                headers={
                    'Cache-Control': 'no-cache',
                    'Connection': 'keep-alive',
                    'X-Accel-Buffering': 'no',
                }
            )

        except Exception as e:
            logger.exception(f"初始化失败: {e}")
            return json_response({"success": False, "error": str(e)}, 500)

    # ===== 历史记录 API =====

    @bp.route('/history', methods=['GET'])
    def list_history():
        """
        获取概念可视化历史记录列表

        Query params:
        - page: 页码，默认 1
        - page_size: 每页数量，默认 20
        - status: 状态过滤（可选）

        Response:
        {
            "success": true,
            "data": {
                "records": [...],
                "total": 10,
                "page": 1,
                "page_size": 20,
                "total_pages": 1
            }
        }
        """
        try:
            page = request.args.get('page', 1, type=int)
            page_size = request.args.get('page_size', 20, type=int)
            status = request.args.get('status', None)

            result = _get_concept_history_service().list_history(
                page=page,
                page_size=page_size,
                status=status,
            )

            return json_response({
                "success": True,
                "data": result
            }, 200)

        except Exception as e:
            logger.exception(f"获取历史列表失败: {e}")
            return json_response({"success": False, "error": str(e)}, 500)

    @bp.route('/history/<record_id>', methods=['GET'])
    def get_history_detail(record_id):
        """
        获取历史记录详情

        Response:
        {
            "success": true,
            "data": {
                "id": "xxx",
                "title": "...",
                "pipeline_data": {...},
                ...
            }
        }
        """
        try:
            safe_record_id = validate_safe_id(record_id, "record_id")
            record = _get_concept_history_service().get_history_detail(safe_record_id)

            if not record:
                return json_response({"success": False, "error": "记录不存在"}, 404)

            return json_response({
                "success": True,
                "data": record
            }, 200)

        except ValueError as e:
            return json_response({"success": False, "error": str(e)}, 400)
        except Exception as e:
            logger.exception(f"获取历史详情失败: {e}")
            return json_response({"success": False, "error": str(e)}, 500)

    @bp.route('/history/<record_id>', methods=['DELETE'])
    def delete_history(record_id):
        """
        删除历史记录

        Response:
        {
            "success": true
        }
        """
        try:
            safe_record_id = validate_safe_id(record_id, "record_id")
            success = _get_concept_history_service().delete_history(safe_record_id)

            if not success:
                return json_response({"success": False, "error": "删除失败或记录不存在"}, 404)

            return json_response({"success": True}, 200)

        except ValueError as e:
            return json_response({"success": False, "error": str(e)}, 400)
        except Exception as e:
            logger.exception(f"删除历史记录失败: {e}")
            return json_response({"success": False, "error": str(e)}, 500)

    @bp.route('/history/repair', methods=['POST'])
    def repair_history():
        """
        修复历史记录的图片信息

        扫描输出目录，补充缺失的 image_count、thumbnail 和 generate.results

        Response:
        {
            "success": true,
            "data": {
                "repaired": 2,
                "failed": 1
            }
        }
        """
        try:
            result = _get_concept_history_service().repair_history()
            return json_response({"success": True, "data": result}, 200)
        except Exception as e:
            logger.exception(f"修复历史记录失败: {e}")
            return json_response({"success": False, "error": str(e)}, 500)

    return bp


