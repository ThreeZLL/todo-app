"""普通菜误报、排除词范围、权限、版本冲突及词库更新后的审核失效。"""
import asyncio
from datetime import datetime
from types import SimpleNamespace
import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from backend.api.v1.endpoints.wildlife import router
from backend.core.database import get_db
from backend.core.deps import get_current_user
from backend.crud import permission
from backend.models.wildlife import WildlifeEntry, WildlifeChange
from backend.schemas.wildlife import WildlifeWrite
from backend.services.wildlife import matches, finding, fingerprint, entries
from backend.services.wildlife_seeds import defaults
from backend.services.wildlife_catalog import catalog
from backend.services.reception_material_rules import review_material


@pytest.mark.parametrize('name', ['冰醉大虾', '冷菜六味碟', '头道菜', '烧仔鸡', '长鱼烧鸡腰', '烧羊肉', '炒茭白肉丝', '蒜泥油麦菜', '南瓜饮食羹', '金品蟹黄汤包', '红烧鲍鱼', '白灼罗氏虾', '脆皮大肠头', '烧牛肉', '狮子头', '松鼠鳜鱼', '猴头菇'])
def test_ordinary_food_unknown_and_old_evidence_do_not_raise_wildlife(name):
    pages = [dict(id=1, active=True, reviewed=True, kind='menu', group='1', data=dict(items=[dict(name=name, risk='unknown', evidence='旧识别结果：穿山甲')]))]
    result = review_material('menu', {}, pages)
    assert all(f['status'] == 'pass' for f in result if f['rule'] in ('C02', 'C03', 'C04'))


@pytest.mark.parametrize('name,category', [('炸禾花雀', 'protected'), ('竹鼠煲', 'prohibited'), ('鹿肉', 'conditional'), ('清蒸鲟鱼', 'conditional')])
def test_concrete_keyword_reports_category_and_source(name, category):
    hit = matches(name)[0]
    assert hit['entry']['category'] == category
    state, text = finding(name)
    assert state == 'review' and hit['keyword'] in text and hit['entry']['name'] in text
    assert '请核实实际食材' in text and 'http' not in text


def test_exclusions_only_mask_matching_span_and_disabled_aliases():
    terms = defaults()
    term = dict(id='custom', name='测试', category='protected', aliases=['测试别名'], keywords=['猴头'], exclusions=['猴头菇'], enabled=True)
    terms.append(term)
    assert not matches('猴头菇', terms)
    assert any(h['entry']['id'] == 'pangolin' for h in matches('猴头菇炖穿山甲', terms))
    assert matches('测试别名', terms)
    term['enabled'] = False
    assert not matches('测试别名', terms)
    assert not matches('穿山甲', [])
    assert fingerprint(terms) != fingerprint(defaults())


def test_seed_schema_and_no_empty_keywords():
    for term in defaults():
        WildlifeWrite.model_validate(term)


def test_official_catalog_coverage_and_restrictions():
    data = catalog()
    rows = data['protected']
    assert len(rows) == 988 and len({r['name'] for r in rows}) == 988
    assert sum(r['group'] for r in rows) == 8
    assert sum(r['level'] == 1 for r in rows) == 235
    assert len(data['prohibited_stop_breeding']) == 45
    assert len(data['prohibited_nonfood_only']) == 19
    terms = {row['name']: row for row in defaults() if row['category'] != 'domestic'}
    assert all(row['name'] in terms for row in rows)
    assert all(name in terms for name in data['prohibited_stop_breeding'] + data['prohibited_nonfood_only'])
    assert '仅限野外种群' in terms['梅花鹿']['condition']
    assert '仅限陆封种群' in terms['黄魟']['condition']
    assert '国家2级' in terms['海南瑶螈']['condition']
    assert '仅限野外种群' in terms['海马属所有种']['condition']
    assert '药用、展示、科研' in terms['蓝孔雀']['condition']
    assert '白臀鹿' in terms['西藏马鹿']['aliases']


def test_official_species_generic_deer_and_fuzzy_evidence_are_distinct():
    assert all(hit['entry']['category'] == 'conditional' for hit in matches('红烧鹿肉'))
    state, message = finding('清炖梅花鹿')
    assert state == 'review' and '梅花鹿' in message and '请核实实际食材' in message
    assert any(hit['entry']['name'] == '海马属所有种' for hit in matches('海马炖鸡'))
    assert any(hit['entry']['name'] == '双斑锦蛇' for hit in matches('红烧双斑锦蛇'))
    assert any(hit['entry']['name'] == '西藏马鹿' for hit in matches('白臀鹿肉'))
    state, message = finding('红烧中华风头燕鸥')
    assert state == 'pass' and not matches('红烧中华风头燕鸥')
    assert not matches('虎皮凤爪') and not matches('狼牙土豆')
    assert {h['entry']['name'] for h in matches('西藏马鹿肉')} == {'西藏马鹿'}


def test_legacy_seed_ids_remain_overridable():
    terms = defaults()
    pangolin = next(row for row in terms if row['id'] == 'pangolin')
    assert pangolin['name'] == '穿山甲' and '国家1级' in pangolin['condition']
    pangolin['enabled'] = False
    assert not matches('红烧穿山甲', terms)
    assert any(h['entry']['name'] == '印度穿山甲' for h in matches('印度穿山甲', terms))


def test_archived_domestic_reference_no_longer_participates():
    from backend.services.wildlife_reference import reference_defaults
    terms = defaults()
    assert not any(row['category'] == 'domestic' for row in terms)
    archived = [row for row in reference_defaults() if row['category'] == 'domestic']
    assert matches('梅花鹿肉', archived) == []
    assert finding('梅花鹿肉', terms + archived) == finding('梅花鹿肉', terms)
    assert '家养畜禽参考' not in finding('梅花鹿肉', terms)[1]


def test_exclusion_dishes_are_independent_and_mask_only_their_span():
    terms = defaults()
    exclusions = [r for r in terms if r['category'] == 'exclusion']
    assert len(exclusions) == 8
    assert all(len(r['keywords']) == 1 and not r['source_url'] for r in exclusions)
    assert all('虎皮' not in r['keywords'] for r in exclusions)
    assert finding('虎皮青椒', terms)[0] == 'pass'
    assert finding('虎皮凤爪', terms)[0] == 'pass'
    assert finding('猴头菇炖穿山甲', terms)[0] == 'review'
    next(r for r in terms if r['name'] == '虎皮青椒')['enabled'] = False
    assert finding('虎皮凤爪', terms)[0] == 'pass'
    assert finding('虎皮青椒配穿山甲', terms)[0] == 'review'


class AsyncFacade:
    def __init__(self, session): self.session = session
    def add(self, value): self.session.add(value)
    def __getattr__(self, name):
        async def call(*args, **kwargs): return getattr(self.session, name)(*args, **kwargs)
        return call


def test_old_disabled_exclusion_bundle_retains_state_and_child_can_be_edited():
    from backend.schemas.wildlife import WildlifeEdit
    from backend.services.wildlife import save

    async def scenario():
        engine = create_engine('sqlite://')
        for model in (WildlifeEntry, WildlifeChange):
            model.__table__.create(engine)
        legacy = next(row for row in defaults() if row['id'] == 'figurative')
        legacy.update(name='菜名修辞及植物名称', keywords='狮子头 蚂蚁上树 虎皮 狼牙土豆 松鼠鳜鱼 松鼠桂鱼 猴头菇'.split(), enabled=False)
        with Session(engine, expire_on_commit=False) as session:
            payload = WildlifeWrite.model_validate(legacy).model_dump()
            session.add(WildlifeEntry(id='figurative', payload=payload, version=3, updated_at=datetime.now()))
            session.commit()
            db = AsyncFacade(session)
            rows = await entries(db)
            exclusions = [r for r in rows if r['category'] == 'exclusion']
            assert all(not r['enabled'] and len(r['keywords']) == 1 for r in exclusions)
            child = next(r for r in exclusions if r['name'] == '虎皮青椒')
            await save(db, 1, WildlifeEdit.model_validate(dict(child, enabled=True)), child['id'])
            rows = await entries(db)
            assert next(r for r in rows if r['id'] == child['id'])['enabled']
            assert not next(r for r in rows if r['id'] == 'figurative')['enabled']
            assert session.get(WildlifeEntry, 'figurative').payload == payload
        engine.dispose()
    asyncio.run(scenario())


def test_api_permission_persistence_conflict_validation_and_log(monkeypatch):
    async def scenario():
        engine = create_engine('sqlite://')
        for model in (WildlifeEntry, WildlifeChange):
            model.__table__.create(engine, checkfirst=True)
            model.__table__.create(engine, checkfirst=True)
        actor = SimpleNamespace(id=7, is_admin=False)
        grants = []
        async def perms(db, user_id): return grants
        async def user(): return actor
        async def db():
            with Session(engine, expire_on_commit=False) as session:
                yield AsyncFacade(session)
        monkeypatch.setattr(permission, 'get_user_permissions', perms)
        app = FastAPI(); app.include_router(router)
        app.dependency_overrides[get_current_user] = user
        app.dependency_overrides[get_db] = db
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url='http://test') as client:
            root = '/api/v1/wildlife-terms'
            assert (await client.get(root)).status_code == 403
            assert (await client.post(root, json=defaults()[0])).status_code == 403
            grants.append('dictionary:manage')
            assert (await client.get(root)).status_code == 403
            grants.append('reception:view')
            assert (await client.get(root)).status_code == 200
            assert (await client.post(root, json=defaults()[0])).status_code == 403
            grants.append('reception:manage')
            initial = (await client.get(root)).json()
            term = next(t for t in initial if t['id'] == 'pangolin')
            invalid = dict(term, source_url='javascript:alert(1)')
            assert (await client.put(root + '/pangolin', json=invalid)).status_code == 422
            term['enabled'] = False
            updated = await client.put(root + '/pangolin', json=term)
            assert updated.status_code == 200, updated.text
            assert updated.json()['version'] == 1
            assert (await client.put(root + '/pangolin', json=term)).status_code == 409
            current = (await client.get(root)).json()
            assert not matches('穿山甲', current)
            assert fingerprint(initial) != fingerprint(current)
            custom = dict(term, name='测试动物', keywords=['测试动物'], enabled=True)
            created = await client.post(root, json=custom)
            assert created.status_code == 201, created.text
            assert matches('测试动物', (await client.get(root)).json())
            reference = dict(created.json(), category='domestic')
            assert (await client.put(root + '/' + reference['id'], json=reference)).status_code == 200
            assert not matches('测试动物', (await client.get(root)).json())
            simple = root + '/simple'
            simple_rows = (await client.get(simple)).json()
            assert all(set(r) == {'id', 'library', 'name', 'aliases', 'enabled', 'version'} for r in simple_rows)
            assert {r['library'] for r in simple_rows} == {'risk', 'exclusion'}
            new = await client.post(simple, json=dict(library='risk', name='测试保护兽', aliases=['测试旧别名'], enabled=True))
            assert new.status_code == 201, new.text
            animal = new.json()
            assert matches('清蒸测试旧别名', (await client.get(root)).json())
            edited = await client.put(simple + '/' + animal['id'], json=dict(animal, name='测试新动物', aliases=['测试新别名']))
            assert edited.status_code == 200, edited.text
            assert not matches('测试保护兽', (await client.get(root)).json())
            assert not matches('测试旧别名', (await client.get(root)).json())
            assert matches('测试新别名', (await client.get(root)).json())
            assert (await client.put(simple + '/' + animal['id'], json=animal)).status_code == 409
            exclusion = await client.post(simple, json=dict(library='exclusion', name='测试新别名糕', aliases=[], enabled=True))
            assert exclusion.status_code == 201
            assert not matches('测试新别名糕', (await client.get(root)).json())
            assert matches('测试新别名糕配穿山甲', defaults() + (await client.get(root)).json())
            grants.clear()
            assert (await client.put(root + '/' + created.json()['id'], json=created.json())).status_code == 403
        with Session(engine) as session:
            logs = session.scalars(select(WildlifeChange)).all()
            assert len(logs) == 6 and logs[0].actor_id == 7
            assert logs[0].before['enabled'] and not logs[0].after['enabled']
        engine.dispose()
    asyncio.run(scenario())
