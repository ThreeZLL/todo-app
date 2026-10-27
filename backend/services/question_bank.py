"""Transactional account documents, migration merge and retry deduplication."""
import copy
import hashlib
import json
import logging
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.question_bank import QuestionAccount, QuestionReceipt
from backend.models.user import User
from backend.schemas.question_bank import DocumentMigration, DocumentResponse, DocumentWrite, validate_records

logger = logging.getLogger(__name__)


class RevisionConflict(Exception):
    pass


def merge_wrong(current: dict, incoming: dict) -> dict:
    """Legacy counters overlap; never sum them during migration."""
    result = copy.deepcopy(current)
    attempts: dict = {}
    for data in (incoming, current):
        entries = [*data.get('attempts', {}).items(), *((i['key'], i) for i in data['items'])]
        for key, count in entries:
            old = attempts.setdefault(key, {'correctCount': 0, 'wrongCount': 0})
            for field in ('correctCount', 'wrongCount'):
                old[field] = max(old[field], count.get(field, 0))
            dates = [d for d in (old.get('lastAnsweredAt'), count.get('lastAnsweredAt')) if d]
            if dates:
                old['lastAnsweredAt'] = max(dates)
    items: dict = {}
    for item in [*incoming['items'], *current['items']]:
        items[item['key']] = {**item, **attempts[item['key']], 'important': bool(item.get('important') or items.get(item['key'], {}).get('important'))}
    result.update(items=list(items.values()), attempts=attempts)
    for field in ('migratedBanks', 'recordedAttempts'):
        result[field] = list(dict.fromkeys([*current.get(field, []), *incoming.get(field, [])]))
    result['attemptAnswers'] = {**incoming.get('attemptAnswers', {}), **current.get('attemptAnswers', {})}
    return result


def merge_records(current: dict[str, str], incoming: dict[str, str]) -> dict[str, str]:
    """Database wins content conflicts; all input remains in the migration archive."""
    result = dict(current)
    for key, raw in incoming.items():
        if key not in result:
            result[key] = raw
            continue
        a, b = json.loads(result[key]), json.loads(raw)
        if key == 'wrong-question-bank:v1':
            merged = merge_wrong(a, b)
        elif key == 'question-bank-library:v1':
            merged = [*a, *(item for item in b if item['id'] not in {q['id'] for q in a})]
        elif key == 'question-bank-edits:v1':
            merged = {**a, 'banks': {**b['banks'], **a['banks']}}
            for bank_id, revision in merged['banks'].items():
                revision['nextId'] = max(revision['nextId'], b['banks'].get(bank_id, {}).get('nextId', 0))
        elif key.startswith('question-bank:') and a.get('sessionId') and b.get('sessionId'):
            merged = copy.deepcopy(a)
            history = {r['id']: r for r in b.get('history', [])}
            history.update({r['id']: r for r in a.get('history', [])})
            if a['sessionId'] != b['sessionId']:
                answered = [q for q in b['sessionQuestions'] if str(q['id']) in b['answers']]
                history.setdefault(b['sessionId'], {'id': b['sessionId'], 'name': b['sessionName'], 'startedAt': b['startedAt'], 'total': len(b['sessionQuestions']), 'answered': len(answered), 'correct': sum(b['answers'][str(q['id'])] == q['answer'] for q in answered)})
            history.pop(a['sessionId'], None)
            merged['history'] = list(history.values())
        else:
            continue
        result[key] = json.dumps(merged, ensure_ascii=False, separators=(',', ':'))
    return validate_records(result)


async def read_document(db: AsyncSession, user_id: int) -> DocumentResponse:
    row = await db.get(QuestionAccount, user_id)
    return DocumentResponse(account_id=user_id, revision=row.revision if row else 0, records=row.records if row else {})


async def write_document(db: AsyncSession, user_id: int, payload: DocumentWrite, *, migration: bool = False) -> DocumentResponse:
    if payload.account_id != user_id:
        raise RevisionConflict('Account changed; this document belongs to a different account')
    # Lock the account owner even before their first document exists.
    await db.execute(select(User.id).where(User.id == user_id).with_for_update())
    row = (await db.execute(select(QuestionAccount).where(QuestionAccount.user_id == user_id).with_for_update().execution_options(populate_existing=True))).scalar_one_or_none()
    canonical = json.dumps(payload.model_dump(exclude={'revision', 'operation_id'}), sort_keys=True, ensure_ascii=False)
    digest = hashlib.sha256(canonical.encode()).hexdigest()
    receipt = (await db.execute(select(QuestionReceipt).where(QuestionReceipt.user_id == user_id, QuestionReceipt.operation_id == payload.operation_id).with_for_update())).scalar_one_or_none()
    if receipt:
        if receipt.digest != digest or receipt.kind != ('migration' if migration else 'write'):
            raise RevisionConflict('Operation identifier was already used with different data')
        return DocumentResponse(account_id=user_id, revision=row.revision, records=row.records)
    revision = row.revision if row else 0
    if revision != payload.revision:
        raise RevisionConflict('Learning data changed on another device; refresh before continuing')
    current = row.records if row else {}
    target = merge_records(current, payload.records) if migration else payload.records
    if not migration and 'wrong-question-bank:v1' in current:
        old = json.loads(current['wrong-question-bank:v1']).get('attempts', {})
        new = json.loads(target.get('wrong-question-bank:v1', '{}')).get('attempts', {})
        if any(new.get(key, {}).get(field, 0) < count.get(field, 0) for key, count in old.items() for field in ('correctCount', 'wrongCount')):
            raise RevisionConflict('Cumulative answer counts cannot decrease')
    if row is None:
        row = QuestionAccount(user_id=user_id, revision=0, records={}, backups=[])
        db.add(row)
    row.backups = [{'revision': revision, 'createdAt': datetime.now(timezone.utc).isoformat(), 'records': current}, *(row.backups or [])][:5]
    row.records = target
    row.revision = revision + 1
    db.add(QuestionReceipt(user_id=user_id, operation_id=payload.operation_id, digest=digest, revision=row.revision, kind='migration' if migration else 'write', original=payload.model_dump() if migration else None))
    await db.flush()
    logger.info('Question document %s user=%s revision=%s', 'migrated' if migration else 'saved', user_id, row.revision)
    return DocumentResponse(account_id=user_id, revision=row.revision, records=row.records)
