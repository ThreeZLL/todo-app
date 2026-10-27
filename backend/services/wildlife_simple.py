"""Two-library UI contract; legacy metadata stays in storage and history only."""
from sqlalchemy.ext.asyncio import AsyncSession
from backend.schemas.wildlife import SimpleWildlifeWrite, SimpleWildlifeEdit, WildlifeWrite, WildlifeEdit
from backend.services import wildlife
from backend.services.menu_recognition import MenuError


def project(row: dict) -> dict:
    aliases = list(dict.fromkeys(row['aliases'] + row['keywords']))
    return dict(id=row['id'], library='exclusion' if row['category'] == 'exclusion' else 'risk',
                name=row['name'], aliases=[w for w in aliases if w != row['name']],
                enabled=row['enabled'], version=row['version'])


async def listing(db: AsyncSession) -> list[dict]:
    return [project(row) for row in await wildlife.entries(db) if row['category'] != 'domestic']


async def save(db: AsyncSession, actor_id: int, payload: SimpleWildlifeWrite, entry_id: str | None = None) -> dict:
    before = next((row for row in await wildlife.entries(db) if row['id'] == entry_id), None) if entry_id else None
    if entry_id and (not before or before['category'] == 'domestic'):
        raise MenuError('WILDLIFE_NOT_FOUND', '词条不存在', 404)
    # Hidden fields cannot keep influencing matching after a visible edit.
    values = dict(name=payload.name, aliases=payload.aliases, keywords=[payload.name], exclusions=[],
                  category='exclusion' if payload.library == 'exclusion' else 'protected', enabled=payload.enabled,
                  source=before['source'] if before else '人工维护', source_url=before['source_url'] if before else '',
                  condition=before['condition'] if before else '')
    if before and payload.library == 'risk' and before['category'] != 'exclusion':
        values['category'] = before['category']
    write = WildlifeEdit(**values, version=payload.version) if isinstance(payload, SimpleWildlifeEdit) else WildlifeWrite(**values)
    return project(await wildlife.save(db, actor_id, write, entry_id))
