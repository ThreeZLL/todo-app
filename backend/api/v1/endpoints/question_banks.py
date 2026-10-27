"""Account-scoped question-bank database API."""
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.database import get_db
from backend.core.deps import get_current_user
from backend.crud.permission import user_has_permission
from backend.models.question_bank import QuestionCatalog
from backend.models.user import User
from backend.schemas.question_bank import CatalogResponse, DocumentMigration, DocumentResponse, DocumentWrite
from backend.services.question_bank import RevisionConflict, read_document, write_document

router = APIRouter(prefix='/api/v1/question-banks', tags=['Question banks'])
Db = Annotated[AsyncSession, Depends(get_db)]


async def access(db: Db, user: User = Depends(get_current_user)) -> User:
    if not user.is_admin and not await user_has_permission(db, user.id, 'python_learning:view'):
        raise HTTPException(403, detail='Question bank access denied')
    return user


Owner = Annotated[User, Depends(access)]


@router.get('/catalog', response_model=list[CatalogResponse], summary='Read database question catalog')
async def catalog(db: Db, user: Owner) -> list[CatalogResponse]:
    rows = (await db.execute(select(QuestionCatalog).order_by(QuestionCatalog.position))).scalars()
    return [CatalogResponse(id=r.id, name=r.name, questions=r.questions) for r in rows]


@router.get('/document', response_model=DocumentResponse, summary='Read own learning document')
async def document(db: Db, user: Owner) -> DocumentResponse:
    return await read_document(db, user.id)


@router.put('/document', response_model=DocumentResponse, summary='Save own learning document with revision check')
async def save(payload: DocumentWrite, db: Db, user: Owner) -> DocumentResponse:
    try:
        result = await write_document(db, user.id, payload)
        await db.commit()
        return result
    except RevisionConflict as exc:
        raise HTTPException(409, detail={'code': 'QUESTION_REVISION_CONFLICT', 'message': str(exc)}) from exc


@router.post('/migrations', response_model=DocumentResponse, summary='Back up and merge own browser learning data')
async def migrate(payload: DocumentMigration, db: Db, user: Owner) -> DocumentResponse:
    try:
        result = await write_document(db, user.id, payload, migration=True)
        await db.commit()
        return result
    except RevisionConflict as exc:
        raise HTTPException(409, detail={'code': 'QUESTION_REVISION_CONFLICT', 'message': str(exc)}) from exc
