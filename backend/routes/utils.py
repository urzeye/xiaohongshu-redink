"""
API 路由工具函数

包含通用的日志记录、错误处理等辅助函数
"""

import logging
import traceback

logger = logging.getLogger(__name__)


def log_request(endpoint: str, data: dict = None):
    """
    记录 API 请求日志

    Args:
        endpoint: API 端点路径
        data: 请求数据（会过滤敏感信息）
    """
    logger.info(f"📥 收到请求: {endpoint}")

    if data:
        # 过滤敏感信息和大数据（图片二进制）
        safe_data = {
            k: v for k, v in data.items()
            if k not in ['images', 'user_images'] and not isinstance(v, bytes)
        }

        # 对图片数据只显示数量
        if 'images' in data:
            safe_data['images'] = f"[{len(data['images'])} 张图片]"
        if 'user_images' in data:
            safe_data['user_images'] = f"[{len(data['user_images'])} 张图片]"

        logger.debug(f"  请求数据: {safe_data}")


def log_error(endpoint: str, error: Exception):
    """
    记录 API 错误日志

    Args:
        endpoint: API 端点路径
        error: 异常对象
    """
    logger.error(f"❌ 请求失败: {endpoint}")
    logger.error(f"  错误类型: {type(error).__name__}")
    logger.error(f"  错误信息: {str(error)}")
    logger.debug(f"  堆栈跟踪:\n{traceback.format_exc()}")


def mask_api_key(key: str) -> str:
    """
    统一遮盖 API Key，保留前后最多 4 位并用 **** 脱敏。

    Args:
        key: 原始 API Key

    Returns:
        str: 遮盖后的 API Key（非空时恒含 ****）
    """
    cleaned = (key or '').strip() if isinstance(key, str) else ''
    if not cleaned:
        return ''
    if len(cleaned) <= 8:
        return '****'
    return f"{cleaned[:4]}****{cleaned[-4:]}"


def is_masked_api_key(value) -> bool:
    """判断传入值是否为前端脱敏占位符（防止将 **** 写回覆盖真实 Key 或发往上游）。"""
    if not isinstance(value, str):
        return False
    cleaned = value.strip()
    if not cleaned:
        return False
    if '****' in cleaned:
        return True
    if len(cleaned) >= 4 and set(cleaned) == {'*'}:
        return True
    return False


def prepare_providers_for_response(providers: dict) -> dict:
    """
    准备返回给前端的 providers 数据

    将 api_key 替换为脱敏版本，避免泄露

    Args:
        providers: 原始服务商配置字典

    Returns:
        dict: 处理后的服务商配置
    """
    result = {}
    if not isinstance(providers, dict):
        return result
    for name, config in providers.items():
        if not isinstance(config, dict):
            continue
        provider_copy = config.copy()

        # 返回脱敏的 api_key
        raw_key = (provider_copy.get('api_key') or '').strip() if isinstance(provider_copy.get('api_key'), str) else ''
        if raw_key:
            provider_copy['api_key_masked'] = mask_api_key(raw_key)
            provider_copy['_has_api_key'] = True
            # 不返回实际值，前端用空字符串表示"不修改"
            provider_copy['api_key'] = ''
        else:
            provider_copy['api_key_masked'] = ''
            provider_copy['_has_api_key'] = False
            provider_copy['api_key'] = ''

        result[name] = provider_copy

    return result
