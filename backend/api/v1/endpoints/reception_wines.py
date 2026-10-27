"""酒水库维护：查看与编辑分别鉴权，沿用报销模块权限码。"""
from typing import Annotated
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from backend.core.database import get_db
from backend.core.permissions import require_permission
from backend.models.user import User
from backend.api.v1.endpoints.expense_menus import MenuRoute
from backend.schemas.reception import WineEntry, WineWrite, WineEdit
from backend.services import reception_wines

router = APIRouter(prefix='/api/v1/reception-wines', tags=['酒水库'], route_class=MenuRoute,
                   dependencies=[Depends(require_permission('reception:view'))])
Db = Annotated[AsyncSession, Depends(get_db)]
Viewer = Annotated[User, Depends(require_permission('reception:view'))]
Manager = Annotated[User, Depends(require_permission('reception:manage'))]


@router.get('', summary='查询酒水库', response_model=list[WineEntry])
async def listing(db: Db, user: Viewer) -> list[dict]:
    return await reception_wines.entries(db)


@router.post('', summary='新增酒水库记录', response_model=WineEntry, status_code=201)
async def create(payload: WineWrite, db: Db, user: Manager) -> dict:
    return await reception_wines.save(db, user.id, payload)


@router.put('/{entry_id}', summary='修改或启停酒水库记录', response_model=WineEntry)
async def edit(entry_id: int, payload: WineEdit, db: Db, user: Manager) -> dict:
    return await reception_wines.save(db, user.id, payload, entry_id)
