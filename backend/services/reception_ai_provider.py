"""复用现有服务端模型连接，错误不当作有效复审。"""
import asyncio
import httpx
from backend.core.config import settings
from backend.schemas.reception_ai import AIResult
from backend.services.menu_recognition import MenuError
from backend.services.reception_ai_input import PROMPT
from backend.services.reception_ai_transport import serialize_input


async def request_review(payload: dict) -> tuple[AIResult, dict]:
    if not settings.deepseek_api_key:
        raise MenuError('AI_REVIEW_UNCONFIGURED', 'AI复审服务尚未配置', 503)
    async with asyncio.timeout(max(1, settings.reception_ai_timeout)):
        async with httpx.AsyncClient(timeout=httpx.Timeout(max(1, settings.reception_ai_timeout), connect=10)) as client:
            result = await client.post(settings.deepseek_api_url,
                headers={'Authorization': f'Bearer {settings.deepseek_api_key}'},
                json={'model': settings.reception_ai_review_model, 'thinking': {'type': 'disabled'},
                      'response_format': {'type': 'json_object'}, 'max_tokens': 12000,
                      'messages': [{'role': 'system', 'content': PROMPT},
                                   {'role': 'user', 'content': serialize_input(payload)}]})
            result.raise_for_status()
            body = result.json(); choice = body['choices'][0]
            if choice.get('finish_reason') != 'stop': raise ValueError('truncated_response')
            parsed = AIResult.model_validate_json(choice['message']['content'])
            usage = body.get('usage') or {}
            if not isinstance(usage, dict): usage = {}
            return parsed, {'model': str(body.get('model') or settings.reception_ai_review_model)[:200],
                            'usage': {k: v for k, v in usage.items() if k in ('prompt_tokens', 'completion_tokens', 'total_tokens') and isinstance(v, int)}}
