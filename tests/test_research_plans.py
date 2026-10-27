"""在独立内存数据库验证填报持久化、权限和版本，不访问业务库。"""
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

# 注册现有模型，使关联字段在隔离数据库中可解析。
from backend.core.app import create_app  # noqa: F401
from backend.api.v1.endpoints.research_plans import router
from backend.core.database import get_db
from backend.core.deps import get_current_user
from backend.crud import permission
from backend.models.digital_project import ConstructionUnit
from backend.models.research_plan import ResearchPlan, ResearchPlanAudit, ResearchPlanExpense
from backend.models.research_salary import ResearchSalary, ResearchSalaryAudit


@pytest.fixture
def client(monkeypatch):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    for model in (ConstructionUnit, ResearchPlan, ResearchPlanExpense, ResearchPlanAudit, ResearchSalary, ResearchSalaryAudit):
        model.__table__.create(engine)
    with Session(engine, expire_on_commit=False) as session:
        session.add(ConstructionUnit(id=1, name="测试研发单位", is_active=True))
        session.commit()
    rights = ["research_plan:view", "research_plan:manage"]
    async def permissions(*args):
        return rights
    monkeypatch.setattr(permission, "get_user_permissions", permissions)
    async def db_override():
        with Session(engine, expire_on_commit=False) as session:
            adapter = SimpleNamespace(add=session.add)
            for method in ("get", "scalar", "scalars", "flush", "refresh"):
                setattr(adapter, method, AsyncMock(side_effect=getattr(session, method)))
            try:
                yield adapter
                session.commit()
            except Exception:
                session.rollback()
                raise
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_db] = db_override
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(id=1, is_admin=False)
    yield TestClient(app), rights, engine
    engine.dispose()


def payload():
    return dict(unit_id=1, project_name="业财一体化", content="业务财务数据协同", start_month="2026-10", end_month="2028-10", nature="联合研发（信息化）", remarks="质保两年", supplemental_notes="人员工资5万元/月", expenses=[
        dict(year=2027, category="资本性支出", amount="60.00", notes="建设款"),
        dict(year=2027, category="人员薪酬及材料", amount="60.00"),
        dict(year=2030, category="资本性支出", amount="24.00", notes="质保金"),
    ])


def test_unit_order_then_start_month_before_pagination(client):
    api, _, engine = client
    names = ["港口发展", "南京西坝港", "江苏靖江港", "河南沈丘港",
             "河南沈丘港（二期）", "佛山富湾港", "南通吕四港", "南京供应链"]
    with Session(engine) as db:
        for index, name in enumerate(reversed(names), start=2):
            db.add(ConstructionUnit(id=index, name=name, is_active=True))
        db.commit()
    expected = []
    for unit_id in range(2, 10):
        for month in ("2027-03", "2026-10", "2026-10"):
            response = api.post("/api/v1/research-plans", json=payload() | {
                "unit_id": unit_id, "start_month": month,
            })
            assert response.status_code == 201, response.text
            expected.append(response.json())
    unknown = api.post("/api/v1/research-plans", json=payload()).json()
    expected.sort(key=lambda row: (names.index(row["unit_name"]), row["start_month"], row["id"]))
    expected.append(unknown)
    actual = []
    for offset in range(0, len(expected), 5):
        page = api.get("/api/v1/research-plans", params={"offset": offset, "limit": 5}).json()
        assert page["total"] == len(expected)
        actual.extend(page["items"])
    assert [row["id"] for row in actual] == [row["id"] for row in expected]


def test_create_read_edit_conflict_and_audit(client):
    api, _, engine = client
    result = api.post("/api/v1/research-plans", json=payload())
    assert result.status_code == 201, result.text
    plan = result.json()
    assert plan["total_amount"] == "144.00"
    assert plan["expenses"][2]["year"] == 2030
    url = f'/api/v1/research-plans/{plan["id"]}'
    assert api.get(url).json()["supplemental_notes"] == "人员工资5万元/月"
    edit = payload() | {"version": 1}
    edit["expenses"] = [dict(year=2029, category="资本性支出", amount="0.00")]
    saved = api.put(url, json=edit)
    assert saved.status_code == 200, saved.text
    assert saved.json()["version"] == 2
    assert saved.json()["total_amount"] == "0.00"
    assert api.put(url, json=edit).status_code == 409
    assert api.get("/api/v1/research-plans", params={"keyword": "业财"}).json()["total"] == 1
    assert api.get("/api/v1/research-plans", params={"unit_id": 2}).json()["total"] == 0
    with Session(engine) as db:
        assert len(list(db.scalars(select(ResearchPlanExpense)))) == 1
        assert [a.action for a in db.scalars(select(ResearchPlanAudit).order_by(ResearchPlanAudit.id))] == ["create", "update"]


@pytest.mark.parametrize("amount", ["", "-1", "1.001", "NaN", "Infinity", "1000000000000"])
def test_invalid_money(client, amount):
    api, _, _ = client
    data = payload()
    data["expenses"][0]["amount"] = amount
    assert api.post("/api/v1/research-plans", json=data).status_code == 422


def test_duplicate_month_range_and_empty_name(client):
    api, _, _ = client
    data = payload()
    data["expenses"].append(data["expenses"][0])
    assert api.post("/api/v1/research-plans", json=data).status_code == 422
    for changes in ({"end_month": "2025-12"}, {"project_name": "  "}, {"expenses": []}, {"unit_id": 999}):
        assert api.post("/api/v1/research-plans", json=payload() | changes).status_code == 422


def test_permissions_cover_list_detail_and_write(client):
    api, rights, _ = client
    created = api.post("/api/v1/research-plans", json=payload()).json()
    url = f'/api/v1/research-plans/{created["id"]}'
    rights[:] = ["research_plan:view"]
    assert api.get(url).status_code == 200
    assert api.post("/api/v1/research-plans", json=payload()).status_code == 403
    assert api.put(url, json=payload() | {"version": 1}).status_code == 403
    rights.clear()
    for path in ("/api/v1/research-plans", "/api/v1/research-plans/units", url):
        assert api.get(path).status_code == 403


def test_inactive_unit_preserves_history_and_missing_plan(client):
    api, _, engine = client
    plan = api.post("/api/v1/research-plans", json=payload()).json()
    with Session(engine) as db:
        db.get(ConstructionUnit, 1).is_active = False
        db.commit()
    assert api.post("/api/v1/research-plans", json=payload()).status_code == 422
    assert api.put(f'/api/v1/research-plans/{plan["id"]}', json=payload() | {"version": 1}).status_code == 200
    assert api.get("/api/v1/research-plans/999").status_code == 404


@pytest.mark.parametrize("nature", ["信息化", "智能化"])
@pytest.mark.parametrize("joint", ["联合研发（信息化）", "联合研发（智能化）"])
def test_joint_nature_conversion_requires_removing_personnel(client, nature, joint):
    api, _, _ = client
    data = payload()
    data["nature"] = joint
    data["expenses"][1]["amount"] = "0.00"
    plan = api.post("/api/v1/research-plans", json=data).json()
    url = f'/api/v1/research-plans/{plan["id"]}'
    changed = data | {"nature": nature, "version": 1}
    rejected = api.put(url, json=changed)
    assert rejected.status_code == 422
    assert rejected.json()["detail"]["code"] == "RESEARCH_NATURE_CONFLICT"
    assert api.get(url).json()["nature"] == joint
    changed["expenses"] = [e for e in data["expenses"] if e["category"] != "人员薪酬及材料"]
    assert api.put(url, json=changed).status_code == 200
    changed.update(nature="智能化" if nature == "信息化" else "信息化", version=2)
    assert api.put(url, json=changed).status_code == 200
    changed.update(nature="联合研发（信息化）", version=3)
    assert api.put(url, json=changed).status_code == 200


def test_filters_and_full_query_summary(client):
    api, _, engine = client
    for changes in ({}, {}, {"nature": "信息化", "start_month": "2027-01", "end_month": "2029-12"}):
        assert api.post("/api/v1/research-plans", json=payload() | changes).status_code == 201
    query = dict(keyword="业财", unit_id=1, nature="联合研发（信息化）", start_year=2026, end_year=2028, limit=1)
    result = api.get("/api/v1/research-plans", params=query).json()
    assert len(result["items"]) == 1
    assert result["total"] == 2
    assert result["total_amount"] == "288.00"
    assert result["capital_amount"] == "168.00"
    second = api.get("/api/v1/research-plans", params=query | {"offset": 1}).json()
    assert second["total_amount"] == "288.00"
    assert second["capital_amount"] == "168.00"
    assert second["items"][0]["id"] != result["items"][0]["id"]
    for key, value in (("nature", "智能化"), ("start_year", 2025), ("end_year", 2027), ("unit_id", 999), ("keyword", "不存在")):
        empty = api.get("/api/v1/research-plans", params=query | {key: value}).json()
        assert empty["total"] == 0
        assert empty["total_amount"] == "0.00"
        assert empty["capital_amount"] == "0.00"
    assert api.get("/api/v1/research-plans").json()["total_amount"] == "432.00"
    with Session(engine) as db:
        db.get(ResearchPlan, result["items"][0]["id"]).is_deleted = True
        db.commit()
    assert api.get("/api/v1/research-plans", params=query).json()["total_amount"] == "144.00"
    assert api.get("/api/v1/research-plans", params=query).json()["capital_amount"] == "84.00"
    for bad in ({"nature": "未知"}, {"start_year": 1999}, {"end_year": 2101}):
        assert api.get("/api/v1/research-plans", params=bad).status_code == 422


def test_joint_subtypes_and_legacy_classification(client):
    api, _, engine = client
    plan = api.post('/api/v1/research-plans', json=payload()).json()
    url = f'/api/v1/research-plans/{plan["id"]}'
    assert api.put(url, json=payload() | {"nature": "联合研发（智能化）", "version": 1}).status_code == 200
    assert api.get('/api/v1/research-plans', params={"nature": "联合研发（智能化）"}).json()["total"] == 1
    assert api.get('/api/v1/research-plans', params={"nature": "联合研发（信息化）"}).json()["total"] == 0
    with Session(engine) as db:
        db.get(ResearchPlan, plan['id']).nature = '联合研发'
        db.commit()
    assert api.get(url).json()['nature'] == '联合研发'
    assert api.get('/api/v1/research-plans').status_code == 200
    assert api.post('/api/v1/research-plans', json=payload() | {"nature": "联合研发"}).status_code == 422
    assert api.put(url, json=payload() | {"version": 2}).status_code == 200


@pytest.mark.parametrize("state", ["正常推进", "暂缓", "取消"])
def test_project_status_round_trip(client, state):
    api, _, _ = client
    plan = api.post('/api/v1/research-plans', json=payload()).json()
    assert plan['project_status'] == '正常推进'
    url = f'/api/v1/research-plans/{plan["id"]}'
    changed = payload() | {'version': 1, 'project_status': state}
    changed.pop('supplemental_notes')
    response = api.put(url, json=changed)
    assert response.status_code == 200
    assert response.json()['project_status'] == state
    assert response.json()['supplemental_notes'] == '人员工资5万元/月'
    assert api.get(url).json()['project_status'] == state
    assert api.get('/api/v1/research-plans').json()['items'][0]['project_status'] == state
    assert api.put(url, json=payload() | {'version': 2}).json()['project_status'] == state
    for bad in ('已结束', '', None):
        assert api.post('/api/v1/research-plans', json=payload() | {'project_status': bad}).status_code == 422


def test_project_status_migration_is_repeatable():
    import asyncio
    from sqlalchemy import text
    from backend.core.research_plan_migrations import ensure_project_status_column

    engine = create_engine('sqlite://')
    with engine.begin() as conn:
        conn.execute(text('CREATE TABLE research_plans (id INTEGER PRIMARY KEY, supplemental_notes TEXT)'))
        conn.execute(text("INSERT INTO research_plans VALUES (1, '原有说明')"))
        adapter = SimpleNamespace(run_sync=AsyncMock(side_effect=lambda fn: fn(conn)), execute=AsyncMock(side_effect=conn.execute))
        async def migrate():
            await ensure_project_status_column(adapter)
            await ensure_project_status_column(adapter)
        asyncio.run(migrate())
        row = conn.execute(text('SELECT project_status, supplemental_notes FROM research_plans')).one()
        assert tuple(row) == ('正常推进', '原有说明')
    engine.dispose()


def test_salary_estimates_roundtrip_permissions_and_conflict(client):
    api, rights, engine = client
    url = '/api/v1/research-plans/salary-estimates'
    assert api.get(url).json()[0]['amount'] is None
    data = {'items': [{'unit_id': 1, 'amount': '5.50', 'version': 0}]}
    result = api.put(url, json=data)
    assert result.status_code == 200, result.text
    assert result.json()[0]['amount'] == '5.50'
    assert api.get(url).json()[0]['version'] == 1
    assert api.put(url, json=data).status_code == 409
    assert api.put(url, json={'items': [{'unit_id': 1, 'amount': '0', 'version': 1}]}).json()[0]['amount'] == '0.00'
    assert api.put(url, json={'items': [{'unit_id': 1, 'amount': None, 'version': 2}]}).json()[0]['amount'] is None
    with Session(engine) as db:
        assert len(list(db.scalars(select(ResearchSalaryAudit)))) == 3
    rights[:] = ['research_plan:view']
    assert api.get(url).status_code == 200
    assert api.put(url, json=data).status_code == 403
    rights.clear()
    assert api.get(url).status_code == 403


def test_salary_batch_rollback_and_validation(client):
    api, _, engine = client
    url = '/api/v1/research-plans/salary-estimates'
    for amount in ['-1', '1.001', 'NaN']:
        assert api.put(url, json={'items': [{'unit_id': 1, 'amount': amount, 'version': 0}]}).status_code == 422
    assert api.put(url, json={'items': [{'unit_id': 1, 'amount': '2', 'version': 0}, {'unit_id': 999, 'amount': '3', 'version': 0}]}).status_code == 422
    assert api.get(url).json()[0]['amount'] is None
    assert api.put(url, json={'items': [{'unit_id': 1, 'amount': '2', 'version': 0}] * 2}).status_code == 422
    with Session(engine) as db:
        assert len(list(db.scalars(select(ResearchSalaryAudit)))) == 0
        db.get(ConstructionUnit, 1).is_active = False
        db.commit()
    assert api.put(url, json={'items': [{'unit_id': 1, 'amount': '2', 'version': 0}]}).status_code == 422
