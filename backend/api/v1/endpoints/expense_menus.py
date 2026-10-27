"""带权限保护的菜单上传、识别、核对、原图和历史接口。"""
from pathlib import PurePosixPath
from typing import Annotated
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import Response
from fastapi.routing import APIRoute
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from backend.core.database import get_db
from backend.core.permissions import require_permission
from backend.models.user import User
from backend.schemas.expense_menu import MenuPage, MenuResponse, MenuRevisionResponse, MenuUpdate, RecognizeRequest
from backend.services import expense_menus as service
from backend.services.menu_recognition import MAX_IMAGE_BYTES, MenuError, validate_image


class MenuRoute(APIRoute):
    """将服务错误统一映射为稳定错误码，避免暴露模型输出或密钥。"""
    def get_route_handler(self):
        original = super().get_route_handler()
        async def handler(request):
            try:
                return await original(request)
            except MenuError as exc:
                raise HTTPException(exc.status, detail={"code": exc.code, "message": exc.message}) from exc
        return handler


router = APIRouter(prefix="/api/v1/expense-menus", tags=["expense-menus"], route_class=MenuRoute,
                   dependencies=[Depends(require_permission("expense_menu:view"))])
Db = Annotated[AsyncSession, Depends(get_db)]
Viewer = Annotated[User, Depends(require_permission("expense_menu:view"))]
Editor = Annotated[User, Depends(require_permission("expense_menu:manage"))]


@router.get("", summary="分页查看菜单", response_model=MenuPage)
async def list_menus(db: Db, user: Viewer, offset: int = Query(0, ge=0), limit: int = Query(20, ge=1, le=100)) -> MenuPage:
    return await service.list_menus(db, user, offset, limit)


@router.post("", summary="上传并保存菜单原图", response_model=MenuResponse, status_code=201)
async def upload_menu(db: Db, user: Editor, file: UploadFile = File(...)):
    try:
        content = await file.read(MAX_IMAGE_BYTES + 1)
        filename = PurePosixPath((file.filename or "menu").replace("\\", "/")).name[:255]
        mime = await run_in_threadpool(validate_image, content, filename, file.content_type or "")
        return await service.create_menu(db, user, filename, mime, content)
    finally:
        await file.close()


@router.get("/{menu_id}", summary="查看菜单详情", response_model=MenuResponse)
async def get_menu(menu_id: int, db: Db, user: Viewer):
    return await service.get_menu(db, user, menu_id)


@router.get("/{menu_id}/source", summary="查看受保护的菜单原图", response_model=None)
async def source_menu(menu_id: int, db: Db, user: Viewer) -> Response:
    menu = await service.get_menu(db, user, menu_id, source=True)
    return Response(menu.source, media_type=menu.mime_type, headers={"Cache-Control": "no-store"})


@router.post("/{menu_id}/recognitions", summary="识别菜单并保存待核对结果", response_model=MenuResponse)
async def recognize_menu(menu_id: int, payload: RecognizeRequest, db: Db, user: Editor):
    return await service.recognize_menu(db, user, menu_id, payload.version)


@router.put("/{menu_id}", summary="保存人工修改或确认菜单", response_model=MenuResponse)
async def update_menu(menu_id: int, payload: MenuUpdate, db: Db, user: Editor):
    return await service.update_menu(db, user, menu_id, payload)


@router.get("/{menu_id}/revisions", summary="查看菜单识别及核对历史", response_model=list[MenuRevisionResponse])
async def menu_revisions(menu_id: int, db: Db, user: Viewer,
                         offset: int = Query(0, ge=0), limit: int = Query(20, ge=1, le=100)):
    return await service.revisions(db, user, menu_id, offset, limit)
