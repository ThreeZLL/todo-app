"""业务招待审核中的动物词库：查看与维护分别鉴权。"""
from typing import Annotated
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from backend.core.database import get_db
from backend.core.permissions import require_permission
from backend.models.user import User
from backend.api.v1.endpoints.expense_menus import MenuRoute
from backend.schemas.wildlife import WildlifeEntry, WildlifeWrite, WildlifeEdit
from backend.services import wildlife
from backend.services import wildlife_simple
from backend.schemas.wildlife import SimpleWildlifeWrite, SimpleWildlifeEdit, SimpleWildlifeEntry

router = APIRouter(prefix='/api/v1/wildlife-terms', tags=['野生动物线索词库'], route_class=MenuRoute,
                   dependencies=[Depends(require_permission('reception:view'))])
Db = Annotated[AsyncSession, Depends(get_db)]
Viewer = Annotated[User, Depends(require_permission('reception:view'))]
Manager = Annotated[User, Depends(require_permission('reception:manage'))]


@router.get('/simple', summary='查询两个简化动物词库', response_model=list[SimpleWildlifeEntry])
async def simple_list(db: Db, user: Viewer) -> list[dict]:
    return await wildlife_simple.listing(db)


@router.post('/simple', summary='新增名称和别名', response_model=SimpleWildlifeEntry, status_code=201)
async def simple_create(payload: SimpleWildlifeWrite, db: Db, user: Manager) -> dict:
    return await wildlife_simple.save(db, user.id, payload)


@router.put('/simple/{entry_id}', summary='编辑或启停名称词条', response_model=SimpleWildlifeEntry)
async def simple_edit(entry_id: str, payload: SimpleWildlifeEdit, db: Db, user: Manager) -> dict:
    return await wildlife_simple.save(db, user.id, payload, entry_id)


@router.get('', summary='查询保护动物及禁食野生动物词库', response_model=list[WildlifeEntry])
async def listing(db: Db, user: Viewer) -> list[dict]:
    return await wildlife.entries(db)


@router.post('', summary='新增动物线索词条', response_model=WildlifeEntry, status_code=201)
async def create(payload: WildlifeWrite, db: Db, user: Manager) -> dict:
    return await wildlife.save(db, user.id, payload)


@router.put('/{entry_id}', summary='修改或停用动物线索词条', response_model=WildlifeEntry)
async def edit(entry_id: str, payload: WildlifeEdit, db: Db, user: Manager) -> dict:
    return await wildlife.save(db, user.id, payload, entry_id)
