"""报销事务、所有权保护、不可覆盖快照和乐观并发控制。"""
import hashlib
import json
from datetime import datetime
from sqlalchemy import select, func, or_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import undefer
from starlette.concurrency import run_in_threadpool
from backend.models.user import User
from backend.models.reception import ReceptionClaim as Claim, ReceptionFile as File, ReceptionPage as Page, ReceptionAudit as Audit, ReceptionEvent as Event
from backend.schemas.reception import ClaimInfo, DOCUMENT_TYPES, PageWrite, Decision, ApplicationPagesWrite
from backend.services.menu_recognition import MenuError
from backend.services import reception_documents as documents
from backend.services import wildlife, wildlife_ai
from backend.services import reception_wines
from backend.services.reception_rules import RULE_VERSION, POLICY
from backend.services.reception_intake import merge_info, confirmation_issues
from backend.services.reception_material_rules import MATERIALS, REQUIRED_MATERIALS, digest, material_input, review_material, opinion


def visible(user: User):
    return True if user.is_admin else Claim.user_id==user.id


async def get(db: AsyncSession, user: User, claim_id: int, version: int | None = None) -> Claim:
    query=select(Claim).where(Claim.id==claim_id,visible(user)).execution_options(populate_existing=True)
    if version is not None: query=query.with_for_update()
    claim=await db.scalar(query)
    if claim is None: raise MenuError('RECEPTION_NOT_FOUND','报销事项不存在或无权访问',404)
    if version is not None and claim.version!=version:
        raise MenuError('RECEPTION_CONFLICT','数据已被更新，请重新打开后核对；本次修改未保存',409)
    return claim


async def pages_for(db: AsyncSession, claim_id: int) -> list[dict]:
    rows=(await db.execute(select(Page,File.filename).join(File,Page.file_id==File.id).where(Page.claim_id==claim_id).order_by(Page.id))).all()
    return [dict(id=p.id,file_id=p.file_id,filename=name,page_number=p.page_number,kind=p.kind,group=p.group,
        data=p.data,original=p.original,reviewed=p.reviewed,active=p.active,recognition_error=p.recognition_error) for p,name in rows]


def event(db: AsyncSession, user: User, claim: Claim, action: str, detail: dict) -> None:
    db.add(Event(claim_id=claim.id,actor_id=user.id,action=action,detail=detail))


def changed(claim: Claim) -> None:
    claim.version+=1
    claim.status='review'
    claim.confirmed_version=None
    claim.confirmed_at=None


async def refresh_info(db: AsyncSession, claim: Claim) -> None:
    """同一事务内更新附件派生汇总，必须先刷新避免读到旧页。"""
    await db.flush()
    claim.info,claim.info_origins=merge_info(claim.info,claim.info_origins,await pages_for(db,claim.id))


async def create(db: AsyncSession, user: User, info: ClaimInfo) -> dict:
    claim=Claim(user_id=user.id,version=1,status='pending',info=info.model_dump(mode='json'))
    db.add(claim); await db.flush(); event(db,user,claim,'创建事项',{'info':claim.info}); await db.commit()
    return await detail(db,user,claim.id)


async def listing(db: AsyncSession, user: User, offset: int, keyword: str, status: str,
                  department: str, applicant: str, start: str, end: str) -> dict:
    conditions=[visible(user)]
    if keyword: conditions.append(or_(select(Page.id).where(Page.claim_id==Claim.id,Page.active==True,Page.kind=='application',Page.data['number'].as_string().contains(keyword,autoescape=True)).exists(),Claim.info['organization'].as_string().contains(keyword,autoescape=True),Claim.info['department'].as_string().contains(keyword,autoescape=True),Claim.info['applicant'].as_string().contains(keyword,autoescape=True)))
    if status: conditions.append(Claim.status==status)
    if department: conditions.append(Claim.info['department'].as_string()==department)
    if applicant: conditions.append(Claim.info['applicant'].as_string()==applicant)
    if start: conditions.append(Claim.info['reception_date'].as_string()>=start)
    if end: conditions.append(Claim.info['reception_date'].as_string()<=end)
    total=await db.scalar(select(func.count()).select_from(Claim).where(*conditions))
    claims=(await db.scalars(select(Claim).where(*conditions).order_by(Claim.updated_at.desc(),Claim.id.desc()).offset(offset).limit(20))).all()
    numbers={c.id:set() for c in claims}
    if claims:
        rows=(await db.execute(select(Page.claim_id,Page.data['number'].as_string()).where(
            Page.claim_id.in_(numbers),Page.active==True,Page.kind=='application'))).all()
        for claim_id,number in rows:
            if number and number.strip(): numbers[claim_id].add(number.strip())
    return {'items':[summary(c,next(iter(numbers[c.id])) if len(numbers[c.id])==1 else '') for c in claims],'total':total or 0}


def summary(claim: Claim, number: str | None = None) -> dict:
    return dict(id=claim.id,version=claim.version,status=claim.status,info={**claim.info, **({'number':number} if number is not None else {})},updated_at=claim.updated_at)


async def detail(db: AsyncSession, user: User, claim_id: int) -> dict:
    claim=await get(db,user,claim_id)
    audits=(await db.scalars(select(Audit).where(Audit.claim_id==claim_id,Audit.scope.in_(('overall','ai_recheck'))).order_by(Audit.id.desc()).limit(20))).all()
    events=(await db.scalars(select(Event).where(Event.claim_id==claim_id).order_by(Event.id.desc()).limit(100))).all()
    pages=await pages_for(db,claim_id)
    reviews,issues=await material_progress(db,claim,pages)
    numbers={p['data']['number'].strip() for p in pages if p['active'] and p['kind']=='application' and p['data'].get('number','').strip()}
    from backend.services import reception_ai
    ai_current = next((a for a in audits if a.scope == 'ai_recheck'), None)
    ai_stale = not await reception_ai.valid(db, user, claim, ai_current) if ai_current else False
    can_decide = await reception_ai.valid(db, user, claim, ai_current, for_decision=True) if ai_current else False
    return {**summary(claim,next(iter(numbers)) if len(numbers)==1 else ''),'pages':pages,
        'materials_confirmed':claim.confirmed_version==claim.version,'confirmed_at':claim.confirmed_at,
        'confirmation_issues':confirmation_issues(claim.info,pages),'info_origins':claim.info_origins or {},
        'material_reviews':reviews,'overall_issues':issues,
        'audits':[dict(id=a.id,version=a.version,rule_version=a.rule_version,policy=a.snapshot['policy'],findings=a.findings,decisions=a.decisions,created_at=a.created_at,opinion=a.snapshot.get('opinion',''), scope=a.scope, ai_metadata=reception_ai.metadata(a), ai_status=a.snapshot.get('ai_status'), limitations=a.snapshot.get('limitations',[]), stale=(ai_stale if a == ai_current else True), can_decide=(can_decide if a == ai_current else False)) for a in audits],
        'events':[dict(id=e.id,actor_id=e.actor_id,action=e.action,detail=e.detail,created_at=e.created_at.isoformat()) for e in events],
        'stale':bool(ai_stale or (audits and (any(r['stale'] for r in reviews.values()) or audits[0].version!=claim.version or audits[0].rule_version!=RULE_VERSION or claim.confirmed_version!=claim.version)))}


async def invoice_candidates(db: AsyncSession, claim: Claim) -> list[dict]:
    """跨事项查重涵盖未完成报销；其他所有人的材料只返回脱敏提示。"""
    from backend.services.reception_invoice_rules import primary_invoices
    rows=(await db.execute(select(Page,File.filename,Claim.user_id).join(File,Page.file_id==File.id)
        .join(Claim,Page.claim_id==Claim.id).where(Page.kind=='invoice',Page.active==True,
        Page.claim_id!=claim.id).order_by(Page.id))).all()
    candidates=[dict(id=p.id,file_id=p.file_id,claim_id=p.claim_id,kind=p.kind,active=p.active,
        data=p.data,reviewed=p.reviewed,filename=name,page_number=p.page_number,
        restricted=owner!=claim.user_id) for p,name,owner in rows]
    visible_ids={p['claim_id'] for p in candidates if not p['restricted']}
    numbers={claim_id:set() for claim_id in visible_ids}
    if visible_ids:
        applications=(await db.execute(select(Page.claim_id,Page.data['number'].as_string()).where(
            Page.claim_id.in_(visible_ids),Page.active==True,Page.kind=='application'))).all()
        for claim_id,number in applications:
            if number and number.strip(): numbers[claim_id].add(number.strip())
    for candidate in candidates:
        values=numbers.get(candidate['claim_id'],set())
        candidate['process_number']=next(iter(values)) if len(values)==1 else ''
        candidate['process_number_conflict']=len(values)>1
    return primary_invoices(candidates)


async def application_candidates(db: AsyncSession, claim: Claim) -> list[dict]:
    """查找其他事项的有效申请页，保留权限标记供结果脱敏。"""
    rows=(await db.execute(select(Page,File.filename,Claim.user_id).join(File,Page.file_id==File.id)
        .join(Claim,Page.claim_id==Claim.id).where(Page.kind=='application',Page.active==True,
        Page.claim_id!=claim.id).order_by(Page.id))).all()
    return [dict(id=p.id,claim_id=p.claim_id,data=p.data,reviewed=p.reviewed,filename=name,
        page_number=p.page_number,restricted=owner!=claim.user_id) for p,name,owner in rows]


async def menu_candidates(db: AsyncSession, claim: Claim) -> list[dict]:
    """仅比较同所有人的有效已复核菜单，避免泄露其他用户的消费明细。"""
    rows=(await db.scalars(select(Page).join(Claim,Page.claim_id==Claim.id).where(
        Page.kind=='menu',Page.active==True,Page.reviewed==True,Page.claim_id!=claim.id,
        Claim.user_id==claim.user_id).order_by(Page.id))).all()
    claim_ids={p.claim_id for p in rows}
    numbers={}
    if claim_ids:
        applications=(await db.execute(select(Page.claim_id,Page.data).where(
            Page.claim_id.in_(claim_ids),Page.kind=='application',Page.active==True))).all()
        for claim_id,data in applications:
            number=str(data.get('number') or '').strip()
            if number: numbers.setdefault(claim_id,set()).add(number)
    return [dict(id=p.id,claim_id=p.claim_id,data=p.data,
                 process_number='、'.join(sorted(numbers.get(p.claim_id,set())))) for p in rows]


def menu_history_digest(candidates: list[dict]) -> str:
    return hashlib.sha256(json.dumps(candidates,sort_keys=True,ensure_ascii=False).encode()).hexdigest()


def invoice_history_digest(candidates: list[dict]) -> str:
    payload=[(p['id'],p['data'].get('number'),p['data'].get('code'),p['reviewed'],p.get('process_number',''),p.get('process_number_conflict',False)) for p in candidates]
    return hashlib.sha256(json.dumps(payload,sort_keys=True).encode()).hexdigest()


def application_history_digest(candidates: list[dict]) -> str:
    fields=('number','reception_date','dining_time','meal','organization','guest_list','host_list')
    payload=[(p['id'],p['reviewed'],{key:p['data'].get(key) for key in fields}) for p in candidates]
    return hashlib.sha256(json.dumps(payload,sort_keys=True,ensure_ascii=False).encode()).hexdigest()


async def material_progress(db: AsyncSession,claim: Claim,pages: list[dict]) -> tuple[dict,list[str]]:
    """各类最新审核及有效性独立计算，历史审核全部保留。"""
    ids=select(func.max(Audit.id)).where(Audit.claim_id==claim.id,Audit.scope!='overall').group_by(Audit.scope)
    rows=(await db.scalars(select(Audit).where(Audit.id.in_(ids)))).all()
    reviews={}
    invoice_digest=invoice_history_digest(await invoice_candidates(db,claim)) if any(a.scope=='invoice' for a in rows) else None
    application_digest=application_history_digest(await application_candidates(db,claim)) if any(a.scope=='application' for a in rows) else None
    menu_digest=menu_history_digest(await menu_candidates(db,claim)) if any(a.scope=='menu' for a in rows) else None
    wildlife_digest = wildlife.fingerprint(await wildlife.entries(db)) if any(a.scope=='menu' for a in rows) else None
    wines = await reception_wines.entries(db) if any(a.scope=='alcohol' for a in rows) else []
    wines_digest = reception_wines.fingerprint(wines)
    for a in rows:
        if a.scope not in MATERIALS: continue
        stale=a.snapshot.get('input_digest')!=digest(a.scope,claim.info,pages,wines)
        if a.scope=='alcohol': stale=stale or a.snapshot.get('wines_digest')!=wines_digest
        if a.scope=='invoice': stale=stale or a.snapshot.get('invoice_history_digest')!=invoice_digest
        if a.scope=='application': stale=stale or a.snapshot.get('application_history_digest')!=application_digest
        if a.scope=='menu': stale=stale or a.snapshot.get('menu_history_digest')!=menu_digest or a.snapshot.get('wildlife_digest')!=wildlife_digest or a.snapshot.get('wildlife_ai_signature')!=wildlife_ai.signature()
        reviews[a.scope]=dict(id=a.id,kind=a.scope,stale=stale,skipped=a.snapshot.get('skipped',False),
            opinion=a.snapshot.get('opinion',''),note=a.decisions.get('note',''),findings=a.findings,created_at=a.created_at)
    issues=confirmation_issues(claim.info,pages)
    for kind,label in REQUIRED_MATERIALS.items():
        if kind not in reviews: issues.append(f'请完成{label}的单项审核'+('或明确不涉及' if kind in ('alcohol',) else ''))
        elif reviews[kind]['stale']: issues.append(f'{label}已变化，请重新保存确认并审核')
    return reviews,issues


async def confirm_application_pages(db: AsyncSession,user: User,claim: Claim,pages: list[dict]) -> None:
    """在单项审核事务中确认全部有效申请页；保留明确异常及逐页前后记录。"""
    if not pages:
        raise MenuError('RECEPTION_APPLICATION_MISSING','请先上传申请单',409)
    if any(not p['reviewed'] and (not p['original'] or p['recognition_error']) for p in pages):
        raise MenuError('RECEPTION_APPLICATION_UNRECOGNIZED','存在尚未成功识别的申请页，请先重试识别或手工填写并确认该页',409)
    changes=[]
    for item in pages:
        row=await page_for(db,claim.id,item['id'])
        before={'data':row.data,'reviewed':row.reviewed}
        data=dict(row.data)
        for key in ('readable','belongs'):
            if data.get(key) in (None,'','unknown'): data[key]='yes'
        row.data=data; row.reviewed=True
        changes.append({'page_id':row.id,'before':before,'after':{'data':data,'reviewed':True}})
    changed(claim)
    event(db,user,claim,'一并确认申请单全部有效页',{'pages':changes})
    await refresh_info(db,claim)


async def review_category(db: AsyncSession,user: User,claim_id: int,kind: str,version: int,skip_reason: str='',confirm_all: bool=False) -> dict:
    """人工确认后的单类审核独立落库；无需其他四类材料已上传。"""
    claim=await get(db,user,claim_id,version); pages=await pages_for(db,claim_id)
    own=[p for p in pages if p['active'] and p['kind']==kind]
    if confirm_all:
        if kind!='application' or skip_reason:
            raise MenuError('RECEPTION_CONFIRM_KIND','一并确认仅适用于业务招待申请单，不能同时跳过',422)
        await confirm_application_pages(db,user,claim,own)
        pages=await pages_for(db,claim_id)
        own=[p for p in pages if p['active'] and p['kind']==kind]
    candidates=await invoice_candidates(db,claim) if kind=='invoice' else await application_candidates(db,claim) if kind=='application' else await menu_candidates(db,claim) if kind=='menu' else []
    wildlife_terms = await wildlife.entries(db) if kind=='menu' else []
    wines = await reception_wines.entries(db) if kind=='alcohol' else []
    wildlife_decisions = {}
    if skip_reason:
        if kind not in ('alcohol','supplement') or own:
            raise MenuError('RECEPTION_SKIP_INVALID','必传材料或已有有效附件的类别不能标记不涉及',409)
        field='stock_alcohol' if kind=='alcohol' else 'special_required'
        if claim.info.get(field)=='yes': raise MenuError('RECEPTION_SKIP_REQUIRED','已确认需要此类材料，不能直接跳过',409)
        if claim.info.get(field)!='no':
            claim.info={**claim.info,field:'no'}; changed(claim)
        findings=[]; summary=f'{MATERIALS[kind]}：经人工确认不涉及。原因：{skip_reason}'
        if kind=='alcohol':
            findings=[f for f in review_material(kind,claim.info,pages,wines=wines) if f['rule'] in {'C06','C07','C08','C12'}]
            summary+='\n'+opinion(findings,'菜单酒水审核')
    else:
        if not own or any(not p['reviewed'] for p in own):
            raise MenuError('RECEPTION_MATERIAL_UNREVIEWED','请上传并逐页保存本类材料的人工复核确认',409)
        if kind=='alcohol':
            if claim.info.get('stock_alcohol')=='no': raise MenuError('RECEPTION_STOCK_CONFLICT','领料单与未领用选择矛盾，请核实领用情况',409)
            if claim.info.get('stock_alcohol')=='unknown':
                raise MenuError('RECEPTION_STOCK_REQUIRED','请先选择公司酒水领用情况：有领用或未领用',422)
        if kind=='menu':
            wildlife_decisions = await wildlife_ai.review_names(pages, wildlife_terms)
        findings=review_material(kind,claim.info,pages,candidates,wildlife_terms,wildlife_decisions,wines)
        summary=opinion(findings,MATERIALS[kind]+'单项审核')
    row=Audit(claim_id=claim.id,version=claim.version,scope=kind,rule_version=RULE_VERSION,
        snapshot={'policy':POLICY,'input':material_input(kind,claim.info,pages,wines),'input_digest':digest(kind,claim.info,pages,wines),
                  'wines_digest':reception_wines.fingerprint(wines) if kind=='alcohol' else None,
                  'invoice_history_digest':invoice_history_digest(candidates) if kind=='invoice' else None,
                  'application_history_digest':application_history_digest(candidates) if kind=='application' else None,
                  'menu_history_digest':menu_history_digest(candidates) if kind=='menu' else None,
                  'wildlife_digest':wildlife.fingerprint(wildlife_terms) if kind=='menu' else None,
                  'wildlife_terms':wildlife_terms if kind=='menu' else [],
                  'wildlife_ai_signature':wildlife_ai.signature() if kind=='menu' else None,
                  'wildlife_ai_results':wildlife_decisions,
                  'skipped':bool(skip_reason),'opinion':summary},findings=findings,decisions={})
    db.add(row); await db.flush()
    _,remaining=await material_progress(db,claim,pages)
    if not remaining and claim.status not in ('processing','completed'): claim.status='ready'
    event(db,user,claim,'单项审核意见已保存',{'kind':kind,'review_id':row.id,'opinion':summary})
    await db.commit(); return await detail(db,user,claim_id)


async def note_category(db: AsyncSession,user: User,claim_id: int,kind: str,version: int,review_id: int,note: str) -> dict:
    claim=await get(db,user,claim_id,version)
    row=await db.scalar(select(Audit).where(Audit.claim_id==claim.id,Audit.scope==kind).order_by(Audit.id.desc()).limit(1))
    pages=await pages_for(db,claim_id)
    wines=await reception_wines.entries(db) if kind=='alcohol' else []
    if not row or row.id!=review_id or row.snapshot.get('input_digest')!=digest(kind,claim.info,pages,wines):
        raise MenuError('RECEPTION_MATERIAL_STALE','该单项审核已变化，请重新审核后填写说明',409)
    before=row.decisions.get('note',''); row.decisions={**row.decisions,'note':note}
    event(db,user,claim,'补充单项审核说明',{'review_id':row.id,'kind':kind,'before':before,'after':note})
    await db.commit(); return await detail(db,user,claim_id)


async def update_info(db: AsyncSession,user: User,claim_id: int,version: int,info: ClaimInfo) -> dict:
    claim=await get(db,user,claim_id,version); old=claim.info; claim.info=info.model_dump(mode='json'); changed(claim)
    origins=dict(claim.info_origins or {})
    for key,value in claim.info.items():
        if old.get(key)!=value: origins[key]={**origins.get(key,{}),'mode':'manual'}
    claim.info_origins=origins
    event(db,user,claim,'修改基本信息',{'before':old,'after':claim.info}); await db.commit(); return await detail(db,user,claim_id)


async def upload(db: AsyncSession,user: User,claim_id: int,version: int,filename: str,mime: str,content: bytes,kind: str,group: str | None) -> dict:
    # 在解析大文件前先验证资源权限。
    await get(db,user,claim_id)
    detected,count=await run_in_threadpool(documents.inspect_file,content,filename,mime)
    claim=await get(db,user,claim_id,version)
    existing=await db.scalar(select(func.count()).select_from(Page).where(Page.claim_id==claim_id))
    if (existing or 0)+count>120: raise MenuError('RECEPTION_PAGE_LIMIT','每笔报销最多保存120页（含历史替换页）')
    digest=hashlib.sha256(content).hexdigest()
    if await db.scalar(select(File.id).join(Page,Page.file_id==File.id).where(File.claim_id==claim_id,File.digest==digest,Page.active==True).limit(1)):
        raise MenuError('RECEPTION_DUPLICATE','本事项已保存相同附件，请在已有页面中调整分类或重新启用',409)
    file=File(claim_id=claim_id,filename=filename,mime=detected,digest=digest,source=content); db.add(file); await db.flush()
    menu_offset=0
    if kind=='menu' and group is None:
        # 每页默认独立分组；追加上传延续编号，避免与已有人工组号相撞。
        groups=(await db.scalars(select(Page.group).where(Page.claim_id==claim_id,Page.kind=='menu',Page.active==True))).all()
        menu_offset=max([len(groups),*(int(g) for g in groups if g.isascii() and g.isdecimal())])
    for n in range(1,count+1):
        page_group=str(menu_offset+n) if kind=='menu' and group is None else group or '1'
        db.add(Page(claim_id=claim_id,file_id=file.id,page_number=n,kind=kind,group=page_group,data=DOCUMENT_TYPES[kind]().model_dump(mode='json'),reviewed=False,active=True))
    changed(claim); event(db,user,claim,'上传附件',{'file_id':file.id,'filename':filename,'pages':count,'kind':kind})
    await refresh_info(db,claim)
    await db.commit(); return await detail(db,user,claim_id)


async def delete_file(db: AsyncSession,user: User,claim_id: int,file_id: int,version: int) -> None:
    """整份附件逻辑删除，保留历史证据；同事务刷新汇总并使审核失效。"""
    claim=await get(db,user,claim_id,version)
    file=await db.scalar(select(File).where(File.id==file_id,File.claim_id==claim_id))
    if file is None: raise MenuError('RECEPTION_FILE_NOT_FOUND','附件不存在或无权访问',404)
    pages=(await db.scalars(select(Page).where(Page.file_id==file_id,Page.claim_id==claim_id,Page.active==True))).all()
    if pages:
        for page in pages: page.active=False
        changed(claim)
        event(db,user,claim,'删除附件',{'file_id':file_id,'filename':file.filename,'page_ids':[p.id for p in pages]})
        await refresh_info(db,claim)
    await db.commit()


async def page_for(db: AsyncSession,claim_id: int,page_id: int) -> Page:
    page=await db.scalar(select(Page).where(Page.id==page_id,Page.claim_id==claim_id).execution_options(populate_existing=True))
    if page is None: raise MenuError('RECEPTION_PAGE_NOT_FOUND','附件页面不存在',404)
    return page


async def update_page(db: AsyncSession,user: User,claim_id: int,page_id: int,payload: PageWrite) -> dict:
    claim=await get(db,user,claim_id,payload.version); page=await page_for(db,claim_id,page_id)
    from pydantic import ValidationError
    try: data=DOCUMENT_TYPES[payload.kind].model_validate(payload.data).model_dump(mode='json')
    except ValidationError as exc: raise MenuError('RECEPTION_DATA_INVALID','材料字段格式无效，请检查日期、金额、数量及文字长度',422) from exc
    if payload.kind=='menu':
        if payload.reviewed and payload.active:
            required={'stamp':'盖章名称（用于发票核对）','dining_date':'菜单日期','diners':'菜单人数'}
            missing=[label for key,label in required.items() if data.get(key) is None or not str(data[key]).strip()]
            if missing:
                raise MenuError('RECEPTION_MENU_REQUIRED','请填写'+'、'.join(missing)+'后再保存审核',422)
        for item in data.get('items',[]):
            item['amount_confirmed']=bool(payload.reviewed and item.get('amount') is not None)
            item['pricing_confirmed']=bool(payload.reviewed and item.get('unit_price') is not None and item.get('quantity') is not None)
    if payload.reviewed and payload.kind=='bundle': raise MenuError('RECEPTION_KIND_REQUIRED','请先将整包页面分配到具体材料类型')
    old=dict(kind=page.kind,group=page.group,data=page.data,reviewed=page.reviewed,active=page.active)
    page.kind=payload.kind; page.group=payload.group; page.data=data; page.reviewed=payload.reviewed; page.active=payload.active
    changed(claim); event(db,user,claim,'复核或调整附件',{'page_id':page.id,'before':old,'after':payload.model_dump(mode='json')})
    await refresh_info(db,claim)
    await db.commit(); return await detail(db,user,claim_id)


async def source(db: AsyncSession,user: User,claim_id: int,page_id: int,original: bool=False) -> tuple[bytes,str]:
    await get(db,user,claim_id); page=await page_for(db,claim_id,page_id)
    file=await db.scalar(select(File).options(undefer(File.source)).where(File.id==page.file_id,File.claim_id==claim_id))
    if original: return file.source,file.mime
    return await run_in_threadpool(documents.render_page,file.source,file.mime,page.page_number),'image/png'


async def update_application_pages(db: AsyncSession,user: User,claim_id: int,payload: ApplicationPagesWrite) -> dict:
    """合并表单按来源页原子保存，原始识别和图片不变。"""
    claim=await get(db,user,claim_id,payload.version)
    rows=(await db.scalars(select(Page).where(Page.claim_id==claim_id,Page.kind=='application',Page.active==True))).all()
    incoming={p.id:p.data.model_dump(mode='json') for p in payload.pages}
    if len(incoming)!=len(payload.pages) or set(incoming)!={p.id for p in rows}:
        raise MenuError('RECEPTION_APPLICATION_PAGES_CHANGED','有效申请页已变化，请重新打开后核对',409)
    updates=[]
    for row in rows:
        if row.data==incoming[row.id]: continue
        updates.append({'page_id':row.id,'before':row.data,'after':incoming[row.id]})
        row.data=incoming[row.id]; row.reviewed=False
    if updates:
        changed(claim)
        event(db,user,claim,'保存合并申请单',{'pages':updates})
        await refresh_info(db,claim)
    await db.commit()
    return await detail(db,user,claim_id)


async def recognize(db: AsyncSession,user: User,claim_id: int,page_id: int,version: int) -> dict:
    await get(db,user,claim_id,version); page=await page_for(db,claim_id,page_id)
    file=await db.scalar(select(File).options(undefer(File.source)).where(File.id==page.file_id))
    content,mime,number,kind=file.source,file.mime,page.page_number,page.kind
    await db.commit()  # 模型等待期间不持有数据库锁或连接。
    try: detected,data=await documents.extract(content,mime,number,kind)
    except MenuError as exc:
        claim=await get(db,user,claim_id,version); page=await page_for(db,claim_id,page_id)
        page.recognition_error=exc.message; event(db,user,claim,'识别失败',{'page_id':page_id,'code':exc.code})
        await db.commit(); raise
    claim=await get(db,user,claim_id,version); page=await page_for(db,claim_id,page_id)
    before=dict(kind=page.kind,data=page.data,original=page.original)
    page.kind=detected; page.data=data; page.original=data; page.reviewed=False; page.recognition_error=None
    changed(claim); event(db,user,claim,'识别附件',{'page_id':page.id,'before':before,'after':data})
    await refresh_info(db,claim)
    await db.commit(); return await detail(db,user,claim_id)


async def confirm_materials(db: AsyncSession,user: User,claim_id: int,version: int) -> dict:
    """显式确认当前材料版本；快照留存，业务异常不阻止确认入库。"""
    claim=await get(db,user,claim_id,version)
    pages=await pages_for(db,claim_id)
    _,issues=await material_progress(db,claim,pages)
    if issues: raise MenuError('RECEPTION_INTAKE_INCOMPLETE','；'.join(issues),409)
    if claim.confirmed_version!=claim.version:
        claim.confirmed_version=claim.version; claim.confirmed_at=datetime.now(); claim.status='ready'
        event(db,user,claim,'确认材料入库',{'version':claim.version,'info':claim.info,'info_origins':claim.info_origins or {},'pages':pages})
        await db.commit()
    return await detail(db,user,claim_id)


async def decide(db: AsyncSession,user: User,claim_id: int,payload: Decision) -> dict:
    claim=await get(db,user,claim_id,payload.version)
    from backend.services import reception_ai
    audit=await reception_ai.latest_valid(db,user,claim,for_decision=True)
    finding=next((f for f in audit.findings if f['key']==payload.finding_key),None)
    if not finding: raise MenuError('RECEPTION_FINDING_NOT_FOUND','审核项不存在',404)
    if payload.outcome=='limited' and not finding.get('limitation'):
        raise MenuError('RECEPTION_LIMITATION_INVALID','仅历史数据范围不足的项目可记录覆盖限制')
    decision={**payload.model_dump(mode='json'),'actor_id':user.id,'at':datetime.now().isoformat()}
    audit.decisions={**audit.decisions,payload.finding_key:decision}
    claim.status='processing'; event(db,user,claim,'处理审核项',{'audit_id':audit.id,**decision})
    await db.commit(); return await detail(db,user,claim_id)


async def complete(db: AsyncSession,user: User,claim_id: int,version: int) -> dict:
    from backend.services.reception_ai import finish
    return await finish(db,user,claim_id,version)
