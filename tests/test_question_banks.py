"""Isolated SQL and API tests; never touch the configured application database."""
import asyncio
import json
from types import SimpleNamespace
from uuid import uuid4

import httpx
import pytest
from fastapi import FastAPI
from pydantic import ValidationError
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from backend.api.v1.endpoints.question_banks import router
from backend.core.database import get_db
from backend.core.deps import get_current_user
from backend.models.question_bank import QuestionAccount, QuestionCatalog, QuestionReceipt
from backend.schemas.question_bank import DocumentMigration, DocumentWrite
from backend.services.question_bank import RevisionConflict, merge_records, read_document, write_document


class AsyncTestSession:
    def __init__(self, session): self.session = session
    async def execute(self, *args, **kwargs): return self.session.execute(*args, **kwargs)
    async def get(self, *args, **kwargs): return self.session.get(*args, **kwargs)
    async def flush(self): self.session.flush()
    async def commit(self): self.session.commit()
    def add(self, item): self.session.add(item)


@pytest.fixture
def db():
    engine = create_engine('sqlite://', poolclass=StaticPool, connect_args={'check_same_thread': False})
    with engine.begin() as conn:
        conn.exec_driver_sql('CREATE TABLE users (id BIGINT PRIMARY KEY)')
        conn.exec_driver_sql('INSERT INTO users VALUES (1), (2)')
        for model in (QuestionAccount, QuestionReceipt, QuestionCatalog):
            model.__table__.create(conn)
    with Session(engine) as session:
        yield AsyncTestSession(session)
    engine.dispose()


def ledger(n):
    return {'wrong-question-bank:v1': json.dumps({'version': 1, 'items': [], 'migratedBanks': [], 'attempts': {'["cdga",1]': {'correctCount': 2, 'wrongCount': n}}})}


def payload(revision=0, count=1, **extra):
    return DocumentWrite(account_id=1, revision=revision, operation_id=uuid4().hex, records=ledger(count), **extra)


def test_sql_retry_revision_isolation_and_rolling_backups(db):
    async def run():
        first = payload()
        saved = await write_document(db, 1, first)
        assert saved.revision == 1
        assert (await write_document(db, 1, first)).revision == 1
        assert (await read_document(db, 2)).records == {}
        with pytest.raises(RevisionConflict): await write_document(db, 2, first)
        with pytest.raises(RevisionConflict): await write_document(db, 1, payload())
        with pytest.raises(RevisionConflict): await write_document(db, 1, payload(1, 0))
        for revision in range(1, 8): await write_document(db, 1, payload(revision, revision + 1))
        row = await db.get(QuestionAccount, 1)
        assert row.revision == 8
        assert len(row.backups) == 5
        assert len(db.session.scalars(select(QuestionReceipt)).all()) == 8
    asyncio.run(run())


def test_migration_backed_up_and_repeated_without_counter_sum(db):
    async def run():
        await write_document(db, 1, payload(0, 3))
        imported = DocumentMigration(account_id=1, revision=1, operation_id=uuid4().hex, records=ledger(5), local_backups='[]')
        saved = await write_document(db, 1, imported, migration=True)
        assert json.loads(saved.records['wrong-question-bank:v1'])['attempts']['["cdga",1]']['wrongCount'] == 5
        assert (await write_document(db, 1, imported, migration=True)).revision == 2
        receipt = await db.get(QuestionReceipt, (1, imported.operation_id))
        assert receipt.original['records'] == ledger(5)
        other_browser = imported.model_copy(update={'revision': 2, 'operation_id': uuid4().hex})
        saved = await write_document(db, 1, other_browser, migration=True)
        assert json.loads(saved.records['wrong-question-bank:v1'])['attempts']['["cdga",1]']['wrongCount'] == 5
        assert merge_records(saved.records, ledger(5)) == saved.records
    asyncio.run(run())


def test_validation_rejects_foreign_keys_and_bad_counts():
    with pytest.raises(ValidationError): DocumentWrite(account_id=1, revision=0, operation_id=uuid4().hex, records={'auth-token': 'secret'})
    with pytest.raises(ValidationError): payload(count=-1)
    with pytest.raises(ValidationError): DocumentWrite(account_id=1, revision=0, operation_id=uuid4().hex, records={'question-bank:cdga:v1': '{"version":1,"answers":{"1":"AB"},"questionId":1}'})


def test_api_owner_permission_and_conflict(db, monkeypatch):
    app = FastAPI()
    app.include_router(router)
    user = SimpleNamespace(id=1, is_admin=True)
    app.dependency_overrides[get_current_user] = lambda: user
    app.dependency_overrides[get_db] = lambda: db
    async def denied(*args): return False
    monkeypatch.setattr('backend.api.v1.endpoints.question_banks.user_has_permission', denied)
    async def run():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url='http://test') as client:
            data = payload().model_dump()
            assert (await client.put('/api/v1/question-banks/document', json=data)).status_code == 200
            assert (await client.put('/api/v1/question-banks/document', json=payload().model_dump())).status_code == 409
            user.id = 2
            assert (await client.get('/api/v1/question-banks/document')).json()['records'] == {}
            assert (await client.put('/api/v1/question-banks/document', json=data)).status_code == 409
            user.is_admin = False
            assert (await client.get('/api/v1/question-banks/document')).status_code == 403
    asyncio.run(run())


def test_full_app_body_middleware_and_authentication(db):
    from backend.core.app import create_app
    app = create_app()
    app.dependency_overrides[get_db] = lambda: db
    async def run():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url='http://localhost') as client:
            assert (await client.get('/api/v1/question-banks/document')).status_code == 401
            app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(id=1, is_admin=True)
            response = await client.put('/api/v1/question-banks/document', json=payload().model_dump())
            assert response.status_code == 200, response.text
            assert response.json()['revision'] == 1
    asyncio.run(run())
