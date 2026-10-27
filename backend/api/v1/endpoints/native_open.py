"""Native WPS launch tickets and scoped downloads."""
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.database import get_db
from backend.core.deps import get_current_user
from backend.core.uploads import ensure_upload_path
from backend.crud.user import get_user_by_id
from backend.models.user import User
from backend.schemas.native_open import NativeOpenRequest, NativeOpenTicket
from backend.services.native_open import issue_ticket, resolve_attachment, validate_ticket

router = APIRouter(prefix='/api/v1/native-open', tags=['本地 WPS'])
DbDep = Annotated[AsyncSession, Depends(get_db)]


@router.post('/tickets', response_model=NativeOpenTicket, summary='创建本地 WPS 打开凭证')
async def create_ticket(request: NativeOpenRequest, db: DbDep,
                        user: User = Depends(get_current_user)) -> NativeOpenTicket:
    """Only users who can view an attachment may delegate its download."""
    attachment = await resolve_attachment(db, user, request)
    return issue_ticket(user.id, request, attachment.file_name)


@router.post('/download', response_model=None, summary='使用附件专用凭证下载到本地 WPS')
async def download(db: DbDep, x_native_ticket: Annotated[str, Header(max_length=4096)]) -> FileResponse:
    """Receive the capability in a header so access logs do not contain it."""
    claims = validate_ticket(x_native_ticket)
    user = await get_user_by_id(db, claims.user_id)
    if user is None or not user.is_active:
        raise HTTPException(401, '用户不存在或已禁用')
    attachment = await resolve_attachment(db, user, claims)
    return FileResponse(ensure_upload_path(attachment.file_path), filename=attachment.file_name,
        media_type='application/octet-stream', headers={'Cache-Control': 'no-store'})
