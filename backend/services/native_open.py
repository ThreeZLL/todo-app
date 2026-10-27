"""Short-lived attachment-only capabilities, separate from login tokens."""
from datetime import datetime, timezone
from pathlib import Path

import jwt
from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.access import check_todo_access
from backend.core.config import settings
from backend.core.uploads import ensure_upload_path
from backend.crud import todo as todo_crud
from backend.models.todo import ProgressLog, ProgressLogAttachment
from backend.models.user import User
from backend.schemas.native_open import NativeOpenClaims, NativeOpenRequest, NativeOpenTicket

WPS_EXTENSIONS = frozenset({'doc', 'docx', 'xls', 'xlsx', 'ppt', 'pptx', 'pdf'})
TICKET_LIFETIME = 120


async def resolve_attachment(db: AsyncSession, user: User, request: NativeOpenRequest) -> ProgressLogAttachment:
    """Recheck task, log ownership, file type and path both at issue and download."""
    todo = await todo_crud.get_todo_with_assignees(db, request.todo_id)
    if todo is None:
        raise HTTPException(404, '任务不存在')
    if not await check_todo_access(db, todo, user, 'view'):
        raise HTTPException(403, '无权访问此附件')
    log = await db.scalar(select(ProgressLog.id).where(
        ProgressLog.id == request.log_id, ProgressLog.todo_id == request.todo_id))
    attachment = await todo_crud.get_attachment(db, request.attachment_id)
    if log is None or attachment is None or attachment.log_id != request.log_id:
        raise HTTPException(404, '附件不存在')
    extension = Path(attachment.file_name).suffix.lower().lstrip('.')
    if extension not in WPS_EXTENSIONS:
        raise HTTPException(400, '此格式不支持用 WPS 打开')
    if not ensure_upload_path(attachment.file_path).is_file():
        raise HTTPException(404, '附件文件已丢失')
    return attachment


def issue_ticket(user_id: int, request: NativeOpenRequest, file_name: str) -> NativeOpenTicket:
    """Issue a two-minute capability that cannot authenticate other API requests."""
    claims = NativeOpenClaims(**request.model_dump(), user_id=user_id,
        exp=int(datetime.now(timezone.utc).timestamp()) + TICKET_LIFETIME, purpose='wps-attachment')
    token = jwt.encode(claims.model_dump(), settings.secret_key, algorithm='HS256')
    return NativeOpenTicket(ticket=token, file_name=file_name,
        extension=Path(file_name).suffix.lower().lstrip('.'), expires_in=TICKET_LIFETIME)


def validate_ticket(token: str) -> NativeOpenClaims:
    """Reject expired, malformed and ordinary access tokens."""
    try:
        claims = NativeOpenClaims.model_validate(jwt.decode(token, settings.secret_key,
            algorithms=['HS256'], options={'require': ['exp', 'purpose']}))
        if claims.purpose != 'wps-attachment':
            raise ValueError('Wrong purpose')
        return claims
    except (jwt.InvalidTokenError, ValidationError, ValueError) as exc:
        raise HTTPException(401, '打开凭证无效或已过期，请在网页重新点击用 WPS 打开') from exc
