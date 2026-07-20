import asyncio
from types import SimpleNamespace

from fastapi.responses import JSONResponse

from backend.api.v1.endpoints import todos as todo_endpoints
from backend.core import app as app_module
from backend.crud import todo as todo_crud


class _EmptyScalars:
    def all(self):
        return []


class _EmptyResult:
    def scalars(self):
        return _EmptyScalars()


class _RecordingDb:
    def __init__(self):
        self.statements = []

    async def execute(self, statement):
        self.statements.append(statement)
        return _EmptyResult()


def test_weekly_report_queries_are_restricted_to_visible_todos():
    db = _RecordingDb()
    asyncio.run(todo_crud.get_weekly_report_data(db, [11, 12]))

    assert len(db.statements) == 2
    for statement in db.statements:
        sql = str(statement)
        assert "todos.id IN" in sql


def test_attachment_download_rejects_attachment_from_another_todo(monkeypatch):
    async def fake_get_todo(_db, _todo_id):
        return SimpleNamespace(id=1)

    async def fake_check_access(_db, _todo, _user, _action):
        return True

    async def fake_get_attachment(_db, _attachment_id):
        return SimpleNamespace(id=9, log_id=8)

    monkeypatch.setattr(todo_endpoints.crud, "get_todo_with_assignees", fake_get_todo)
    monkeypatch.setattr(todo_endpoints, "check_todo_access", fake_check_access)
    monkeypatch.setattr(todo_endpoints.crud, "get_attachment", fake_get_attachment)

    try:
        asyncio.run(
            todo_endpoints.get_attachment(
                todo_id=1,
                log_id=7,
                attachment_id=9,
                db=object(),
                current_user=SimpleNamespace(id=3),
            )
        )
    except Exception as exc:
        assert getattr(exc, "status_code", None) == 404
    else:
        raise AssertionError("cross-todo attachment was accepted")


def test_excel_preview_checks_todo_access_before_loading_attachment(monkeypatch):
    attachment_loaded = False

    async def fake_get_todo(_db, _todo_id):
        return SimpleNamespace(id=1)

    async def fake_check_access(_db, _todo, _user, _action):
        return False

    async def fake_get_attachment(_db, _attachment_id):
        nonlocal attachment_loaded
        attachment_loaded = True
        return None

    monkeypatch.setattr(todo_endpoints.crud, "get_todo_with_assignees", fake_get_todo)
    monkeypatch.setattr(todo_endpoints, "check_todo_access", fake_check_access)
    monkeypatch.setattr(todo_endpoints.crud, "get_attachment", fake_get_attachment)

    try:
        asyncio.run(
            todo_endpoints.preview_excel_attachment(
                todo_id=1,
                log_id=7,
                attachment_id=9,
                db=object(),
                current_user=SimpleNamespace(id=3),
            )
        )
    except Exception as exc:
        assert getattr(exc, "status_code", None) == 403
    else:
        raise AssertionError("unauthorized Excel preview was accepted")
    assert attachment_loaded is False


def test_static_route_rejects_paths_outside_frontend_root(monkeypatch, tmp_path):
    frontend_root = tmp_path / "dist"
    frontend_root.mkdir()
    (tmp_path / "secret.txt").write_text("secret", encoding="utf-8")
    monkeypatch.setattr(app_module, "FRONTEND_DIST", frontend_root)

    application = app_module.create_app()
    route = next(route for route in application.routes if getattr(route, "path", None) == "/{full_path:path}")
    response = asyncio.run(route.endpoint("../secret.txt"))

    assert isinstance(response, JSONResponse)
    assert response.status_code == 404