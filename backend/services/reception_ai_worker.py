"""数据库队列轮询；进程间条件认领，超时中断明确失败。"""
import asyncio
import logging
from datetime import datetime, timedelta, timezone
from sqlalchemy import select, update
from sqlalchemy.orm import lazyload
from sqlalchemy.ext.asyncio import AsyncSession
from backend.core.config import settings
from backend.core.database import AsyncSessionLocal
from backend.models.reception import ReceptionAIJob as Job, ReceptionAudit as Audit
from backend.models.user import User
from backend.services import reception_ai as service
from backend.services.reception_ai_provider import request_review
from backend.services.reception_ai_result import aggregate
from backend.services.reception_ai_input import checksum, PROMPT
from backend.services.menu_recognition import MenuError

logger = logging.getLogger(__name__)


async def authorized_actor(db: AsyncSession, job: Job) -> User:
    from backend.crud.permission import get_user_permissions
    user = await db.scalar(select(User).options(lazyload('*')).where(User.id == job.actor_id))
    if user is None or not user.is_active:
        raise MenuError('AI_REVIEW_ACTOR_MISSING', '操作人已失效', 409)
    if not user.is_admin and not {'reception:view', 'reception:manage'} <= set(await get_user_permissions(db, user.id)):
        raise MenuError('AI_REVIEW_PERMISSION_CHANGED', '操作权限已变化', 403)
    return user


async def execute(job_id: int, session_factory=AsyncSessionLocal) -> None:
    """冻结数据调用模型，保存前再次核对全部输入；会话不跨网络调用持锁。"""
    async with session_factory() as db:
        claimed = await db.execute(update(Job).where(Job.id == job_id, Job.status == 'queued')
                                   .values(status='running', started_at=datetime.now(timezone.utc).replace(tzinfo=None)))
        if claimed.rowcount != 1:
            await db.rollback(); return
        await db.commit()
        job = await db.scalar(select(Job).where(Job.id == job_id))
        payload = job.payload
    result_snapshot = None
    try:
        async with session_factory() as db:
            job = await db.scalar(select(Job).where(Job.id == job_id))
            user = await authorized_actor(db, job)
            _, current = await service.current_input(db, user, job.claim_id, payload['claim_version'])
            if checksum(current) != job.input_digest:
                raise MenuError('AI_REVIEW_INPUT_CHANGED', '复审输入已变化', 409)
        result, metadata = await request_review(payload)
        async with session_factory() as db:
            await db.execute(update(Job).where(Job.id == job_id, Job.status == 'running').values(status='validating'))
            await db.commit()
        findings, summary = aggregate(payload, result)
        result_snapshot = {'response': result.model_dump(), 'provider': metadata}
        async with session_factory() as db:
            job = await db.scalar(select(Job).where(Job.id == job_id).with_for_update())
            if job.status != 'validating': return
            job.result = result_snapshot
            user = await authorized_actor(db, job)
            claim, current = await service.current_input(db, user, job.claim_id, payload['claim_version'])
            if checksum(current) != job.input_digest:
                job.status = 'stale'; job.error_code = 'AI_REVIEW_INPUT_CHANGED'
            else:
                by_key = {f['key']: f for f in findings}
                decisions = {k: v for k, v in payload['human_decisions'].items() if k in by_key}
                # 说明被模型指出不足的项目必须重新处理。
                if any(f['title'].startswith('人工说明待补充：') for f in findings):
                    for f in findings:
                        if f['title'].startswith('人工说明待补充：'): decisions.pop(f['key'], None)
                from backend.services.reception_rules import RULE_VERSION, POLICY
                status = 'incomplete' if result.limitations else 'completed'
                audit = Audit(claim_id=job.claim_id, version=claim.version, scope='ai_recheck', rule_version=RULE_VERSION,
                    snapshot={'policy': POLICY, 'input_digest': job.input_digest, 'input': payload,
                              'prompt': PROMPT, 'ai_status': status, 'opinion': summary,
                              'response': result.model_dump(), 'provider': metadata,
                              'limitations': result.limitations}, findings=findings, decisions=decisions)
                db.add(audit); await db.flush()
                # 当前结果本身加入下一次复审上下文；保存其稳定的校验基线，避免自我失效。
                _, validation_input = await service.current_input(db, user, claim.id)
                audit.snapshot = {**audit.snapshot, 'validation_input': validation_input, 'validation_digest': checksum(validation_input)}
                job.audit_id = audit.id; job.status = status
                claim.confirmed_version = claim.version; claim.confirmed_at = datetime.now(); claim.status = 'processing'
                from backend.services.receptions import event
                event(db, user, claim, 'AI复审结果已保存', {'job_id': job.id, 'audit_id': audit.id, 'status': status})
            job.finished_at = datetime.now(timezone.utc).replace(tzinfo=None)
            await db.commit()
    except asyncio.CancelledError:
        await fail(job_id, 'AI_REVIEW_INTERRUPTED', session_factory)
        raise
    except Exception as exc:
        # 仅输出异常类型，不输出原文、网络响应或密钥。
        logger.warning('AI review job %s failed: %s', job_id, type(exc).__name__)
        code = exc.code if isinstance(exc, MenuError) else 'AI_REVIEW_INVALID_RESULT' if isinstance(exc, (ValueError, KeyError, TypeError, IndexError)) else 'AI_REVIEW_PROVIDER_FAILED'
        await fail(job_id, code, session_factory, result_snapshot)


async def fail(job_id: int, code: str, session_factory=AsyncSessionLocal, result: dict | None = None) -> None:
    async with session_factory() as db:
        await db.execute(update(Job).where(Job.id == job_id, Job.status.in_(service.ACTIVE))
                         .values(status='stale' if code in ('RECEPTION_CONFLICT', 'AI_REVIEW_MATERIAL_STALE', 'AI_REVIEW_INPUT_CHANGED') else 'failed',
                                 error_code=code, result=result, finished_at=datetime.now(timezone.utc).replace(tzinfo=None)))
        await db.commit()


async def recover_interrupted(db: AsyncSession) -> None:
    cutoff = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(seconds=max(1, settings.reception_ai_timeout) + 90)
    await db.execute(update(Job).where(Job.status.in_(('running', 'validating')), Job.started_at < cutoff)
                     .values(status='failed', error_code='AI_REVIEW_INTERRUPTED', finished_at=datetime.now(timezone.utc).replace(tzinfo=None)))
    await db.commit()


async def run_worker() -> None:
    running: set[asyncio.Task] = set()
    try:
        while True:
            try:
                async with AsyncSessionLocal() as db:
                    await recover_interrupted(db)
                    slots = max(0, max(1, settings.reception_ai_concurrency) - len(running))
                    ids = list((await db.scalars(select(Job.id).where(Job.status == 'queued').order_by(Job.id).limit(slots))).all()) if slots else []
                for job_id in ids:
                    task = asyncio.create_task(execute(job_id)); running.add(task); task.add_done_callback(running.discard)
            except Exception as exc:
                logger.warning('AI review queue unavailable: %s', type(exc).__name__)
            await asyncio.sleep(2)
    finally:
        for task in running: task.cancel()
        await asyncio.gather(*running, return_exceptions=True)
