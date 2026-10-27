"""AI复审业务事务：冻结输入、排队、过期检查、读取及完成条件。"""
import json
from datetime import datetime
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from backend.models.user import User
from backend.models.reception import ReceptionClaim as Claim
from backend.models.reception import ReceptionAIJob as Job, ReceptionAudit as Audit
from backend.schemas.reception_ai import StartAIReview
from backend.services.menu_recognition import MenuError
from backend.services.reception_ai_input import build_input, checksum
from backend.services.reception_ai_input import PROMPT
from backend.services.reception_ai_transport import serialize_input
from backend.core.config import settings

ACTIVE = ('queued', 'running', 'validating')


async def current_input(db: AsyncSession, user: User, claim_id: int, version: int | None = None) -> tuple[Claim, dict]:
    from backend.services import receptions as service
    claim = await service.get(db, user, claim_id, version)
    pages = await service.pages_for(db, claim_id)
    reviews, issues = await service.material_progress(db, claim, pages)
    if issues: raise MenuError('AI_REVIEW_MATERIAL_STALE', '请先完成四类有效单项审核：' + '；'.join(issues), 409)
    # 仅加入领用明细唯一匹配的酒水库售价/容量，不把整库或库存成本发给模型。
    from backend.services import reception_wines
    wines = await reception_wines.entries(db) if any(p['active'] and p['kind'] == 'alcohol' for p in pages) else []
    payload = build_input(claim.info, pages, reviews, wines)
    payload['claim_version'] = claim.version
    # 历史依据仅提供单项中实际用到的结果及其引用，不发送其他事项整包。
    latest = await db.scalar(select(Audit).where(Audit.claim_id == claim_id, Audit.scope == 'ai_recheck').order_by(Audit.id.desc()).limit(1))
    payload['human_decisions'] = {**latest.snapshot.get('input', {}).get('human_decisions', {}), **latest.decisions} if latest else {}
    if latest and latest.version == claim.version:
        for finding in latest.findings:
            if finding['key'].startswith('AI:'):
                payload['existing_findings'].append({**finding, 'id': 'ai:' + finding['key'], 'kind': 'ai'})
    allowed_decisions = {f['key'] if f['kind'] == 'ai' else 'SRC:' + checksum(f['id'])[:24]
                         for f in payload['existing_findings']}
    payload['human_decisions'] = {key: value for key, value in payload['human_decisions'].items() if key in allowed_decisions}
    for key, decision in payload['human_decisions'].items():
        payload['refs'][f'decisions.{key}.note'] = {'value': decision.get('note', ''), 'page_id': None}
    return claim, payload


async def start(db: AsyncSession, user: User, claim_id: int, request: StartAIReview) -> Job:
    claim, payload = await current_input(db, user, claim_id, request.version)
    input_chars = len(serialize_input(payload)) + len(PROMPT)
    if input_chars > settings.reception_ai_max_input_chars:
        raise MenuError('AI_REVIEW_INPUT_TOO_LARGE',
            f'精简后的复审内容共{input_chars:,}字符，超过当前容量{settings.reception_ai_max_input_chars:,}字符。'
            '本次任务未创建，材料未截断；请联系管理员调整复审容量后重试。', 422)
    digest = checksum(payload)
    running = await db.scalar(select(Job).where(Job.claim_id == claim_id, Job.status.in_(ACTIVE)).order_by(Job.id.desc()).limit(1))
    if running:
        if running.input_digest != digest:
            raise MenuError('AI_REVIEW_BUSY', '已有复审任务执行中，请等待结束后按新版本重试', 409)
        return running
    if not request.force:
        previous = await db.scalar(select(Job).where(Job.claim_id == claim_id, Job.input_digest == digest,
                                                     Job.status == 'completed').order_by(Job.id.desc()).limit(1))
        if previous: return previous
    job = Job(claim_id=claim_id, actor_id=user.id, input_digest=digest, status='queued', payload=payload)
    db.add(job); await db.flush()
    from backend.services.receptions import event
    event(db, user, claim, '发起AI复审', {'job_id': job.id, 'input_digest': digest})
    await db.commit(); await db.refresh(job)
    return job


async def get_job(db: AsyncSession, user: User, claim_id: int, job_id: int) -> Job:
    from backend.services.receptions import get
    await get(db, user, claim_id)
    job = await db.scalar(select(Job).where(Job.id == job_id, Job.claim_id == claim_id))
    if not job: raise MenuError('AI_REVIEW_NOT_FOUND', '复审任务不存在或无权访问', 404)
    return job


async def valid(db: AsyncSession, user: User, claim: Claim, audit: Audit, *, for_decision: bool = False) -> bool:
    if audit.scope != 'ai_recheck' or audit.snapshot.get('ai_status') != 'completed': return False
    try:
        job = await db.scalar(select(Job).where(Job.claim_id == claim.id).order_by(Job.id.desc()).limit(1))
        if job is None or job.audit_id != audit.id or job.status != 'completed': return False
        _, payload = await current_input(db, user, claim.id)
        if for_decision:
            original = json.loads(json.dumps(audit.snapshot.get('validation_input', audit.snapshot['input'])))
            for value in (original, payload):
                value.pop('human_decisions', None)
                value['refs'] = {k:v for k,v in value['refs'].items() if not k.startswith('decisions.')}
            return audit.version == claim.version and checksum(original) == checksum(payload)
        return audit.version == claim.version and audit.snapshot.get('validation_digest', audit.snapshot.get('input_digest')) == checksum(payload)
    except MenuError:
        return False


async def latest_valid(db: AsyncSession, user: User, claim: Claim, *, for_decision: bool = False) -> Audit:
    audit = await db.scalar(select(Audit).where(Audit.claim_id == claim.id, Audit.scope == 'ai_recheck').order_by(Audit.id.desc()).limit(1))
    if audit is None or not await valid(db, user, claim, audit, for_decision=for_decision):
        raise MenuError('AI_REVIEW_STALE', '请完成当前版本的AI复审后继续', 409)
    return audit


async def finish(db: AsyncSession, user: User, claim_id: int, version: int) -> dict:
    from backend.services import receptions as service
    claim = await service.get(db, user, claim_id, version)
    audit = await latest_valid(db, user, claim)
    pending = []
    for f in audit.findings:
        if f['status'] in ('pass', 'na'): continue
        decision = audit.decisions.get(f['key'], {})
        allowed = ('confirmed', 'explained', 'limited') if f.get('limitation') else ('confirmed', 'explained')
        if f['status'] == 'incomplete' or f.get('requires_correction') or decision.get('outcome') not in allowed:
            pending.append(f['key'])
    if pending: raise MenuError('RECEPTION_UNRESOLVED', '尚有未处理或资料不足的项目：' + '、'.join(pending[:12]), 409)
    claim.status = 'completed'
    service.event(db, user, claim, '完成AI复审处理', {'audit_id': audit.id, 'note': '不等于报销审批通过'})
    await db.commit(); return await service.detail(db, user, claim_id)


async def latest_job(db: AsyncSession, user: User, claim_id: int) -> Job | None:
    from backend.services.receptions import get
    await get(db, user, claim_id)
    return await db.scalar(select(Job).where(Job.claim_id == claim_id).order_by(Job.id.desc()).limit(1))


async def get_result(db: AsyncSession, user: User, claim_id: int, review_id: int) -> dict:
    from backend.services.receptions import get
    claim = await get(db, user, claim_id)
    result = await db.scalar(select(Audit).where(Audit.id == review_id, Audit.claim_id == claim_id, Audit.scope == 'ai_recheck'))
    if result is None: raise MenuError('AI_REVIEW_NOT_FOUND', '复审记录不存在或无权访问', 404)
    return dict(id=result.id, version=result.version, rule_version=result.rule_version, scope=result.scope,
        policy=result.snapshot['policy'], ai_metadata=metadata(result), findings=result.findings, decisions=result.decisions,
        created_at=result.created_at, opinion=result.snapshot.get('opinion',''), ai_status=result.snapshot.get('ai_status'),
        limitations=result.snapshot.get('limitations',[]), stale=not await valid(db,user,claim,result),
        can_decide=await valid(db,user,claim,result,for_decision=True))


def metadata(audit: Audit) -> dict:
    if audit.scope != 'ai_recheck': return {}
    signature = audit.snapshot.get('input', {}).get('signature', {})
    provider = audit.snapshot.get('provider', {})
    return {'model': provider.get('model', signature.get('model', '')),
            'prompt_version': signature.get('prompt_version', ''),
            'catalog_version': signature.get('catalog_version', ''),
            'usage': provider.get('usage', {})}
