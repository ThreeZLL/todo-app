"""菜单核心链路使用隔离 SQLite 验证，不触碰业务数据库或外部模型。"""
import asyncio
import io
from types import SimpleNamespace

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from PIL import Image
from pydantic import ValidationError
from sqlalchemy import BigInteger, create_engine
from sqlalchemy.ext.compiler import compiles, deregister
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

import main  # 注册现有 ORM 关联类型，同时覆盖应用导入检查
from backend.api.v1.endpoints.expense_menus import router
from backend.core.database import get_db
from backend.core.deps import get_current_user
from backend.crud import permission
from backend.models.expense_menu import ExpenseMenu, ExpenseMenuRevision
from backend.schemas.expense_menu import MenuContent, MenuUpdate
from backend.services import expense_menus, menu_recognition


def image_bytes() -> bytes:
    stream = io.BytesIO()
    Image.new("RGB", (100, 100), "white").save(stream, format="PNG")
    return stream.getvalue()


class AsyncFacade:
    """让真实同步 SQLite 事务复用异步 service 接口。"""
    def __init__(self, session: Session) -> None:
        self.session = session

    def add(self, value):
        self.session.add(value)

    def __getattr__(self, name):
        async def call(*args, **kwargs):
            return getattr(self.session, name)(*args, **kwargs)
        return call


@pytest.fixture
def menu_client(monkeypatch):
    @compiles(BigInteger, "sqlite")
    def sqlite_bigint(_type, _compiler, **_kw):
        return "INTEGER"
    engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    for table in (ExpenseMenu.__table__, ExpenseMenuRevision.__table__):
        table.create(engine)
    actor = SimpleNamespace(id=1, is_admin=False)
    grants = {"expense_menu:view", "expense_menu:manage"}
    async def fake_permissions(_db, _id):
        return list(grants)
    async def db_dependency():
        with Session(engine, expire_on_commit=False) as session:
            try:
                yield AsyncFacade(session)
                session.commit()
            except Exception:
                session.rollback()
                raise
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_db] = db_dependency
    app.dependency_overrides[get_current_user] = lambda: actor
    monkeypatch.setattr(permission, "get_user_permissions", fake_permissions)
    with TestClient(app) as client:
        yield client, actor, grants
    engine.dispose()
    deregister(BigInteger)


def upload(client):
    response = client.post('/api/v1/expense-menus', files={"file": ("../menu.png", image_bytes(), "image/png")})
    assert response.status_code == 201, response.text
    return response.json()


def test_upload_recognize_edit_confirm_history_and_conflict(menu_client, monkeypatch):
    client, actor, _ = menu_client
    menu = upload(client)
    assert menu['filename'] == 'menu.png'
    path = f"/api/v1/expense-menus/{menu['id']}"
    assert client.get(path + '/source').content == image_bytes()
    async def fake_recognize(_content, _mime):
        return MenuContent(items=[{"name": "清蒸鱼", "unit_price": "68.00", "amount": "68.00"}], total="68.00")
    monkeypatch.setattr(expense_menus, "recognize", fake_recognize)
    response = client.post(path + '/recognitions', json={"version": 1})
    assert response.status_code == 200, response.text
    recognized = response.json()
    assert recognized['status'] == 'recognized'
    content = recognized['content']
    assert client.put(path, json={"version": 2, "content": content, "confirm": True}).status_code == 422
    content['items'][0]['unit_price'] = '66.50'
    content['items'][0]['needs_review'] = False
    saved = client.put(path, json={"version": 2, "content": content, "confirm": True})
    assert saved.status_code == 200, saved.text
    assert saved.json()['status'] == 'confirmed'
    stale = client.put(path, json={"version": 2, "content": content})
    assert stale.status_code == 409
    history = client.get(path + '/revisions').json()
    assert len(history) == 3
    assert history[1]['content']['items'][0]['unit_price'] == '68.00'
    assert client.get(path).json()['content']['items'][0]['unit_price'] == '66.50'
    actor.id = 2
    assert client.get('/api/v1/expense-menus').json()['total'] == 0
    for suffix in ('', '/source', '/revisions'):
        assert client.get(path + suffix).status_code == 404
    assert client.put(path, json={"version": 3, "content": content}).status_code == 404
    assert client.post(path + '/recognitions', json={"version": 3}).status_code == 404
    actor.is_admin = True
    assert client.get(path).status_code == 200


def test_permissions_invalid_upload_and_failure_preserves_source(menu_client, monkeypatch):
    client, _, grants = menu_client
    grants.remove('expense_menu:manage')
    assert client.post('/api/v1/expense-menus', files={"file": ("menu.png", image_bytes(), "image/png")}).status_code == 403
    grants.add('expense_menu:manage')
    assert client.post('/api/v1/expense-menus', files={"file": ("menu.png", b'not an image', "image/png")}).status_code == 400
    menu = upload(client)
    async def failure(_content, _mime):
        raise menu_recognition.MenuError('MENU_AI_TIMEOUT', 'timeout', 504)
    monkeypatch.setattr(expense_menus, 'recognize', failure)
    path = f"/api/v1/expense-menus/{menu['id']}"
    assert client.post(path + '/recognitions', json={"version": 1}).status_code == 504
    assert client.get(path).json()['version'] == 1
    assert client.get(path + '/source').content == image_bytes()
    grants.clear()
    assert client.get(path).status_code == 403


@pytest.mark.parametrize('value', ['-1', 'NaN', 'Infinity', '1.234', '100000000'])
def test_invalid_money(value):
    with pytest.raises(ValidationError):
        MenuContent(items=[{"name": "鱼", "unit_price": value}])


def test_image_type_and_size():
    with pytest.raises(menu_recognition.MenuError):
        menu_recognition.validate_image(image_bytes(), 'menu.jpg', 'image/jpeg')
    with pytest.raises(menu_recognition.MenuError):
        menu_recognition.validate_image(b'x' * (menu_recognition.MAX_IMAGE_BYTES + 1), 'menu.png', 'image/png')
    with pytest.raises(ValidationError):
        MenuUpdate(version=1, content=MenuContent(), confirm=True)


def test_provider_request_and_untrusted_output(monkeypatch):
    real_client = httpx.AsyncClient
    monkeypatch.setattr(menu_recognition.settings, 'deepseek_api_key', 'test-key')
    def respond(request):
        import json
        body = json.loads(request.content)
        assert body['model'] == menu_recognition.settings.menu_recognition_model
        assert body['messages'][1]['content'][1]['image_url']['url'].startswith('data:image/png;base64,')
        return httpx.Response(200, json={"choices": [{"finish_reason": "stop", "message": {
            "content": '{"items":[{"name":"鱼","unit_price":"68.00","needs_review":false}]}'
        }}]})
    monkeypatch.setattr(menu_recognition.httpx, 'AsyncClient', lambda **kwargs: real_client(transport=httpx.MockTransport(respond), **kwargs))
    result = asyncio.run(menu_recognition.recognize(image_bytes(), 'image/png'))
    assert result.items[0].needs_review is True
