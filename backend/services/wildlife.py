"""全局词库维护、快照指纹和确定性菜单匹配。"""
import hashlib
import json
import re
import unicodedata
from functools import lru_cache
from datetime import datetime, timezone
from uuid import uuid4
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from backend.models.wildlife import WildlifeEntry as Row, WildlifeChange
from backend.schemas.wildlife import WildlifeWrite, WildlifeEdit
from backend.services.wildlife_seeds import defaults
from backend.services.menu_recognition import MenuError


async def entries(db: AsyncSession) -> list[dict]:
    """读取内置词库及持久化覆盖项；GET不进行初始化写入。"""
    result = {e['id']: e for e in defaults()}
    stored_ids = set()
    for row in (await db.scalars(select(Row).order_by(Row.id))).all():
        stored_ids.add(row.id)
        result[row.id] = dict(**row.payload, id=row.id, version=row.version, updated_at=row.updated_at.isoformat())
    legacy = result.get('figurative')
    old_bundles = [set('狮子头 蚂蚁上树 虎皮青椒 松鼠鳜鱼 松鼠桂鱼 猴头菇'.split()),
                   set('狮子头 蚂蚁上树 虎皮 狼牙土豆 松鼠鳜鱼 松鼠桂鱼 猴头菇'.split())]
    if legacy and legacy['name'] == '菜名修辞及植物名称' and not legacy['aliases'] and set(legacy['keywords']) in old_bundles:
        # Split the old built-in bundle without erasing its enable/disable choice.
        # Independently edited child entries always take precedence.
        for seed in defaults():
            if seed['category'] == 'exclusion' and seed['id'] not in stored_ids:
                result[seed['id']]['enabled'] = legacy['enabled']
        legacy.update(name='狮子头', keywords=['狮子头'], condition='菜名修辞；仅屏蔽“狮子头”片段，其他文字继续检查。')
    # Compatibility view only: preserve persisted versions and audit history.
    for entry in result.values():
        if entry['category'] == 'conditional' and '第303号' in entry['source']:
            entry['source'] = '人工维护的笼统动物称呼（待核实具体物种，非禁食认定依据）'
            entry['source_url'] = ''
        if entry['id'] == 'figurative':
            entry['keywords'] = list(dict.fromkeys(w for word in entry['keywords'] for w in
                                                  (['虎皮青椒', '虎皮凤爪'] if word == '虎皮' else [word])))
    return sorted(result.values(), key=lambda e: (e['category'], e['name'], e['id']))


def fingerprint(values: list[dict]) -> str:
    return hashlib.sha256(json.dumps(sorted(values, key=lambda e: e['id']), ensure_ascii=False, sort_keys=True).encode()).hexdigest()


async def save(db: AsyncSession, actor_id: int, payload: WildlifeWrite, entry_id: str | None = None) -> dict:
    """乐观版本检查与审计日志同事务提交；停用也走该接口。"""
    before = next((e for e in await entries(db) if e['id'] == entry_id), None) if entry_id else None
    if entry_id and before is None:
        raise MenuError('WILDLIFE_NOT_FOUND', '词条不存在', 404)
    if before and (not isinstance(payload, WildlifeEdit) or payload.version != before['version']):
        raise MenuError('WILDLIFE_CONFLICT', '词条已更新，请刷新后重试', 409)
    values = payload.model_dump(exclude={'version'})
    key = entry_id or uuid4().hex
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    version = (before['version'] if before else 0) + 1
    if before and before['version']:
        changed = await db.execute(update(Row).where(Row.id == key, Row.version == before['version'])
                                   .values(payload=values, version=version, updated_at=now))
        if changed.rowcount != 1:
            raise MenuError('WILDLIFE_CONFLICT', '词条已更新，请刷新后重试', 409)
    else:
        db.add(Row(id=key, payload=values, version=version, updated_at=now))
    after = dict(**values, id=key, version=version, updated_at=now.isoformat())
    db.add(WildlifeChange(entry_id=key, actor_id=actor_id, before=before, after=after))
    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise MenuError('WILDLIFE_CONFLICT', '词条已更新，请刷新后重试', 409) from exc
    return after


@lru_cache(maxsize=8192)
def normalize(value: str) -> str:
    return ''.join(c for c in unicodedata.normalize('NFKC', value).lower() if not c.isspace() and not unicodedata.category(c).startswith('P'))


def matches(name: str, values: list[dict] | None = None) -> list[dict]:
    """仅匹配当前复核菜名，不复用可能已过期的OCR依据或unknown分类。

    排除词按片段屏蔽；优先名称/别名命中，仅按名称和别名包含匹配，不猜测相近字。
    """
    values = defaults() if values is None else values
    text = normalize(name)
    for entry in values:
        if entry['enabled'] and entry['category'] == 'exclusion':
            for word in sorted([entry['name']] + entry['keywords'] + entry['aliases'], key=len, reverse=True):
                text = text.replace(normalize(word), '|')
    hits = []
    for entry in values:
        if not entry['enabled'] or entry['category'] in ('exclusion', 'domestic'):
            continue
        candidate = text
        words = [word for word in [entry['name']] + entry['keywords'] + entry['aliases'] if normalize(word) and normalize(word) in candidate]
        if words:
            hits.append(dict(entry=entry, keyword=max(words, key=len), match_type='名称或别名'))
    if hits:
        return _specific_hits(hits, text)
    return hits


def _specific_hits(hits: list[dict], text: str) -> list[dict]:
    """Prefer specific species for the same text span; retain separate ingredients."""
    spans = [[m.span() for m in re.finditer(re.escape(normalize(h['keyword'])), text)] for h in hits]
    result = []
    for i, hit in enumerate(hits):
        def covered(start: int, end: int) -> bool:
            for j, other in enumerate(hits):
                if i == j:
                    continue
                for left, right in spans[j]:
                    if right - left > end - start and left <= start and right >= end:
                        return True
                    # 鹿肉 at the end of 西藏马鹿肉 is a generic description of
                    # that same ingredient, not a second unidentified species.
                    if hit['entry']['category'] == 'conditional' and other['entry']['category'] in ('protected', 'prohibited'):
                        if right - left >= end - start and max(left, start) < min(right, end):
                            return True
            return False
        if not spans[i] or not all(covered(start, end) for start, end in spans[i]):
            result.append(hit)
    return result


def finding(name: str, values: list[dict] | None = None) -> tuple[str, str]:
    values = defaults() if values is None else values
    hits = matches(name, values)
    if not hits:
        return 'pass', '当前菜名未命中保护动物及禁食野生动物词库线索。'
    details = []
    for hit in hits:
        entry = hit['entry']
        details.append(f'菜名“{name}”命中“{hit["keyword"]}”，对应动物词条“{entry["name"]}”，请核实实际食材。')
    return 'review', '；'.join(dict.fromkeys(details))
