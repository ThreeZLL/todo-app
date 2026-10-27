"""酒水库：维护品种、规格、容量与售价，供领料单审核比对和限价折算。"""
import hashlib
import json
from datetime import datetime
from decimal import Decimal
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from backend.models.reception import ReceptionWine as Row
from backend.schemas.reception import WineWrite, WineEdit
from backend.services.menu_recognition import MenuError
from backend.services.reception_rules import normalized


def serialize(row: Row) -> dict:
    """统一输出结构；金额保留 Decimal，由响应模型负责序列化。"""
    return {'id': row.id, 'name': row.name, 'specification': row.specification or '',
            'kind': row.kind or 'other', 'bottle_ml': row.bottle_ml, 'bottle_price': row.bottle_price,
            'enabled': bool(row.enabled), 'notes': row.notes or '', 'version': row.version,
            'updated_at': row.updated_at.isoformat() if row.updated_at else ''}


async def entries(db: AsyncSession) -> list[dict]:
    """返回全部记录；停用记录保留在库中，只在匹配时排除。"""
    rows = (await db.scalars(select(Row).order_by(Row.name, Row.specification, Row.id))).all()
    return [serialize(row) for row in rows]


def fingerprint(rows: list[dict]) -> str:
    """审核快照指纹；排除更新时间，仅对影响判断的字段取摘要。"""
    keys = ('id', 'name', 'specification', 'kind', 'bottle_ml', 'bottle_price', 'enabled')
    payload = [{key: str(row.get(key)) if isinstance(row.get(key), Decimal) else row.get(key) for key in keys} for row in rows]
    return hashlib.sha256(json.dumps(sorted(payload, key=lambda row: row['id']), ensure_ascii=False, sort_keys=True).encode()).hexdigest()


async def save(db: AsyncSession, actor_id: int, payload: WineWrite | WineEdit, entry_id: int | None = None) -> dict:
    """新增或修改酒水库记录；修改用版本号防止并发覆盖，不提供物理删除。"""
    row: Row | None = None
    if entry_id is not None:
        row = await db.scalar(select(Row).where(Row.id == entry_id))
        if row is None:
            raise MenuError('WINE_NOT_FOUND', '酒水库记录不存在', 404)
        if not isinstance(payload, WineEdit) or payload.version != row.version:
            raise MenuError('WINE_CONFLICT', '酒水库记录已更新，请刷新后重试', 409)
    values = payload.model_dump(exclude={'version'})
    now = datetime.now()
    if row is not None:
        changed = await db.execute(update(Row).where(Row.id == entry_id, Row.version == row.version)
                                   .values(**values, version=row.version + 1, updated_at=now, updated_by=actor_id))
        if changed.rowcount != 1:
            await db.rollback()
            raise MenuError('WINE_CONFLICT', '酒水库记录已更新，请刷新后重试', 409)
    else:
        row = Row(**values, version=1, updated_at=now, updated_by=actor_id)
        db.add(row)
    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise MenuError('WINE_CONFLICT', '酒水库记录已更新，请刷新后重试', 409) from exc
    await db.refresh(row)
    return serialize(row)


def lookup(rows: list[dict]) -> dict[str, list[dict]]:
    """按规范化后的品种分组；仅启用记录参与审核，同品种多规格时需人工区分。"""
    result: dict[str, list[dict]] = {}
    for row in rows:
        if not row.get('enabled', True):
            continue
        result.setdefault(normalized(row.get('name')), []).append(row)
    return result


def match(index: dict[str, list[dict]], name: str | None, specification: str | None = None) -> tuple[dict | None, bool]:
    """按品种及明确填写的规格匹配；缺规格只允许唯一品种记录。"""
    rows = index.get(normalized(name), [])
    if normalized(specification):
        rows = [row for row in rows if normalized(row.get('specification')) == normalized(specification)]
    if len(rows) == 1:
        return rows[0], False
    return None, len(rows) > 1
