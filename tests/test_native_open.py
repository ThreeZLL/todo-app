"""Native downloads must preserve attachment permissions and token isolation."""
import asyncio
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock

import jwt
import pytest
from fastapi import HTTPException
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.core.config import settings
from backend.core.security import create_access_token, decode_token
from backend.schemas.native_open import NativeOpenRequest
from backend.services import native_open as service
from backend.api.v1.endpoints import native_open as endpoint

REQUEST = NativeOpenRequest(todo_id=1, log_id=2, attachment_id=3)


def test_ticket_is_scoped_and_not_a_login_token():
    result = service.issue_ticket(7, REQUEST, '验收.docx')
    claims = service.validate_ticket(result.ticket)
    assert (claims.user_id, claims.todo_id, claims.log_id, claims.attachment_id) == (7, 1, 2, 3)
    assert result.extension == 'docx'
    assert result.expires_in == 120
    assert decode_token(result.ticket).get('type') != 'access'


@pytest.mark.parametrize('variant', ['access', 'expired', 'tampered', 'purpose', 'missing'])
def test_rejects_invalid_tickets(variant):
    claims = {**REQUEST.model_dump(), 'user_id': 7, 'purpose': 'wps-attachment',
              'exp': int(datetime.now(timezone.utc).timestamp()) + 120}
    if variant == 'expired': claims['exp'] = 1
    if variant == 'purpose': claims['purpose'] = 'other'
    if variant == 'missing': del claims['exp']
    token = jwt.encode(claims, settings.secret_key, algorithm='HS256')
    if variant == 'access': token = create_access_token(7, 'test')
    if variant == 'tampered': token = token[:-5] + 'AAAAA'
    with pytest.raises(HTTPException) as error:
        service.validate_ticket(token)
    assert error.value.status_code == 401


def setup_attachment(monkeypatch, tmp_path):
    file = tmp_path / 'test.docx'
    file.write_bytes(b'test')
    attachment = SimpleNamespace(log_id=2, file_name='test.docx', file_path=str(file))
    monkeypatch.setattr(service.todo_crud, 'get_todo_with_assignees', AsyncMock(return_value=SimpleNamespace(id=1)))
    monkeypatch.setattr(service.todo_crud, 'get_attachment', AsyncMock(return_value=attachment))
    monkeypatch.setattr(service, 'check_todo_access', AsyncMock(return_value=True))
    monkeypatch.setattr(service, 'ensure_upload_path', lambda _: file)
    return AsyncMock(scalar=AsyncMock(return_value=2)), attachment


@pytest.mark.parametrize('case,status', [('allowed', 200), ('denied', 403), ('wrong_log', 404), ('wrong_task', 404), ('exe', 400)])
def test_attachment_authorization(monkeypatch, tmp_path, case, status):
    db, attachment = setup_attachment(monkeypatch, tmp_path)
    if case == 'denied': service.check_todo_access.return_value = False
    if case == 'wrong_log': attachment.log_id = 999
    if case == 'wrong_task': db.scalar.return_value = None
    if case == 'exe': attachment.file_name = 'test.exe'
    if status == 200:
        assert asyncio.run(service.resolve_attachment(db, SimpleNamespace(id=7), REQUEST)) is attachment
    else:
        with pytest.raises(HTTPException) as error:
            asyncio.run(service.resolve_attachment(db, SimpleNamespace(id=7), REQUEST))
        assert error.value.status_code == status


def test_download_rechecks_user_and_permission(monkeypatch):
    ticket = service.issue_ticket(7, REQUEST, 'test.docx').ticket
    monkeypatch.setattr(endpoint, 'get_user_by_id', AsyncMock(return_value=SimpleNamespace(id=7, is_active=False)))
    resolve = AsyncMock(side_effect=HTTPException(403, 'denied'))
    monkeypatch.setattr(endpoint, 'resolve_attachment', resolve)
    with pytest.raises(HTTPException) as error:
        asyncio.run(endpoint.download(AsyncMock(), ticket))
    assert error.value.status_code == 401
    resolve.assert_not_awaited()
    endpoint.get_user_by_id.return_value.is_active = True
    with pytest.raises(HTTPException) as error:
        asyncio.run(endpoint.download(AsyncMock(), ticket))
    assert error.value.status_code == 403
    resolve.assert_awaited_once()


def test_http_issue_download_and_authentication(monkeypatch, tmp_path):
    db, attachment = setup_attachment(monkeypatch, tmp_path)
    app = FastAPI()
    app.include_router(endpoint.router)
    app.dependency_overrides[endpoint.get_db] = lambda: db
    client = TestClient(app)
    assert client.post('/api/v1/native-open/tickets', json=REQUEST.model_dump()).status_code == 401
    user = SimpleNamespace(id=7, is_active=True)
    app.dependency_overrides[endpoint.get_current_user] = lambda: user
    monkeypatch.setattr(endpoint, 'get_user_by_id', AsyncMock(return_value=user))
    monkeypatch.setattr(endpoint, 'ensure_upload_path', lambda _: attachment.file_path)
    issued = client.post('/api/v1/native-open/tickets', json=REQUEST.model_dump())
    assert issued.status_code == 200
    downloaded = client.post('/api/v1/native-open/download', headers={'X-Native-Ticket': issued.json()['ticket']})
    assert downloaded.status_code == 200
    assert downloaded.content == b'test'
    assert downloaded.headers['cache-control'] == 'no-store'
    assert client.post('/api/v1/native-open/download', headers={'X-Native-Ticket': create_access_token(7, 'test')}).status_code == 401
