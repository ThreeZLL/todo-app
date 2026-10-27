"""报销审核HTTP层，沿用统一认证及稳定错误响应。"""
from pathlib import PurePosixPath
from typing import Annotated
from fastapi import APIRouter, Depends, File, Form, Query, UploadFile
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession
from backend.api.v1.endpoints.expense_menus import MenuRoute
from backend.core.database import get_db
from backend.core.permissions import require_permission
from backend.models.user import User
from backend.models.reception import ReceptionAIJob
from backend.schemas.reception import ClaimInfo, ClaimWrite, PageWrite, Version, Decision, ClaimDetail, ClaimList, Kind, DOCUMENT_TYPES
from backend.services import receptions as service
from backend.services.reception_documents import MAX_BYTES
from backend.services.reception_rules import CATALOG, POLICY, RULE_VERSION
from backend.services.reception_application_rules import TITLES, LEGACY_APPLICATION_RULES
from backend.schemas.reception import MaterialKind, MaterialReviewWrite, MaterialNoteWrite
from backend.schemas.reception import ApplicationPagesWrite, AuditResponse

router=APIRouter(prefix='/api/v1/receptions',tags=['receptions'],route_class=MenuRoute,dependencies=[Depends(require_permission('reception:view'))])
Db=Annotated[AsyncSession,Depends(get_db)]
Viewer=Annotated[User,Depends(require_permission('reception:view'))]
Editor=Annotated[User,Depends(require_permission('reception:manage'))]


@router.get('/configuration',summary='读取表单与审核规则版本',response_model=dict)
async def configuration(user: Viewer) -> dict:
    rules = {k:v for k,v in CATALOG.items() if k not in LEGACY_APPLICATION_RULES | {'M04','F04','I03'}}
    rules.update({f'AP{n:02}': {'title':title, 'group':'申请与审批', 'source':'制度及2026-10-09确认业务口径'} for n,title in enumerate(TITLES,1)})
    return {'info':ClaimInfo.model_json_schema(),'documents':{k:v.model_json_schema() for k,v in DOCUMENT_TYPES.items()},'rules':rules,'policy':POLICY,'rule_version':RULE_VERSION}


@router.get('',summary='分页查询报销事项',response_model=ClaimList)
async def listing(db: Db,user: Viewer,offset: int=Query(0,ge=0),keyword: str=Query('',max_length=100),
                  status: str='',department: str='',applicant: str='',start: str='',end: str='') -> dict:
    return await service.listing(db,user,offset,keyword,status,department,applicant,start,end)


@router.post('',summary='新建报销事项',response_model=ClaimDetail,status_code=201)
async def create(info: ClaimInfo,db: Db,user: Editor) -> dict:
    return await service.create(db,user,info)


@router.get('/{claim_id}',summary='查看报销材料及审核历史',response_model=ClaimDetail)
async def detail(claim_id: int,db: Db,user: Viewer) -> dict:
    return await service.detail(db,user,claim_id)


@router.put('/{claim_id}',summary='保存报销基本信息',response_model=ClaimDetail)
async def update(claim_id: int,payload: ClaimWrite,db: Db,user: Editor) -> dict:
    return await service.update_info(db,user,claim_id,payload.version,payload.info)


@router.post('/{claim_id}/files',summary='分区上传PDF或图片原件',response_model=ClaimDetail,status_code=201)
async def upload(claim_id: int,db: Db,user: Editor,version: int=Form(...,ge=1),kind: Kind=Form(...),
                 group: str | None=Form(None,min_length=1,max_length=80),file: UploadFile=File(...)) -> dict:
    try:
        await service.get(db,user,claim_id)
        content=await file.read(MAX_BYTES+1)
        filename=PurePosixPath((file.filename or 'attachment').replace('\\','/')).name[:255]
        return await service.upload(db,user,claim_id,version,filename,file.content_type or '',content,kind,group)
    finally: await file.close()


@router.put('/{claim_id}/pages/{page_id}',summary='保存页面分类与人工复核内容',response_model=ClaimDetail)
async def update_page(claim_id: int,page_id: int,payload: PageWrite,db: Db,user: Editor) -> dict:
    return await service.update_page(db,user,claim_id,page_id,payload)


@router.delete('/{claim_id}/files/{file_id}',summary='删除整份附件并保留历史记录',status_code=204,response_model=None)
async def delete_file(claim_id: int,file_id: int,db: Db,user: Editor,version: int=Query(...,ge=1)) -> Response:
    await service.delete_file(db,user,claim_id,file_id,version)
    return Response(status_code=204)


@router.get('/{claim_id}/pages/{page_id}/image',summary='预览受保护的原件页面',response_model=None)
async def image(claim_id: int,page_id: int,db: Db,user: Viewer,original: bool=False) -> Response:
    content,mime=await service.source(db,user,claim_id,page_id,original)
    return Response(content,media_type=mime,headers={'Cache-Control':'no-store'})


@router.post('/{claim_id}/pages/{page_id}/recognitions',summary='识别单页并保留原始提取',response_model=ClaimDetail)
async def recognize(claim_id: int,page_id: int,payload: Version,db: Db,user: Editor) -> dict:
    return await service.recognize(db,user,claim_id,page_id,payload.version)


@router.post('/{claim_id}/audits',summary='按已确认规则执行审核',response_model=ClaimDetail)
async def audit(claim_id: int,payload: Version,db: Db,user: Editor) -> dict:
    from backend.services.menu_recognition import MenuError
    await service.get(db,user,claim_id,payload.version)
    raise MenuError('AI_REVIEW_REQUIRED','整体审核已改为AI复审，请使用AI复审入口',409)


@router.post('/{claim_id}/materials/{kind}/reviews',summary='保存单类材料审核意见',response_model=ClaimDetail)
async def review_material(claim_id: int,kind: MaterialKind,payload: MaterialReviewWrite,db: Db,user: Editor) -> dict:
    return await service.review_category(db,user,claim_id,kind,payload.version,payload.skip_reason,payload.confirm_all)


@router.put('/{claim_id}/application-pages',summary='按来源页保存合并申请单',response_model=ClaimDetail)
async def application_pages(claim_id: int,payload: ApplicationPagesWrite,db: Db,user: Editor) -> dict:
    return await service.update_application_pages(db,user,claim_id,payload)


@router.put('/{claim_id}/materials/{kind}/note',summary='填写单类材料人工补充意见',response_model=ClaimDetail)
async def material_note(claim_id: int,kind: MaterialKind,payload: MaterialNoteWrite,db: Db,user: Editor) -> dict:
    return await service.note_category(db,user,claim_id,kind,payload.version,payload.review_id,payload.note)


@router.post('/{claim_id}/confirmation',summary='确认复核后的材料入库',response_model=ClaimDetail)
async def confirm(claim_id: int,payload: Version,db: Db,user: Editor) -> dict:
    return await service.confirm_materials(db,user,claim_id,payload.version)


@router.post('/{claim_id}/decisions',summary='记录人工问题处理结论',response_model=ClaimDetail)
async def decide(claim_id: int,payload: Decision,db: Db,user: Editor) -> dict:
    return await service.decide(db,user,claim_id,payload)


@router.post('/{claim_id}/completion',summary='完成人工复核（非报销审批）',response_model=ClaimDetail)
async def complete(claim_id: int,payload: Version,db: Db,user: Editor) -> dict:
    return await service.complete(db,user,claim_id,payload.version)


from backend.schemas.reception_ai import StartAIReview, JobResponse
from backend.services import reception_ai


@router.post('/{claim_id}/ai-reviews', summary='发起AI复审任务', response_model=JobResponse, status_code=202)
async def start_ai_review(claim_id: int, payload: StartAIReview, db: Db, user: Editor) -> ReceptionAIJob:
    return await reception_ai.start(db, user, claim_id, payload)


@router.get('/{claim_id}/ai-review-jobs/{job_id}', summary='读取AI复审任务状态', response_model=JobResponse)
async def ai_review_job(claim_id: int, job_id: int, db: Db, user: Viewer) -> ReceptionAIJob:
    return await reception_ai.get_job(db, user, claim_id, job_id)


@router.get('/{claim_id}/ai-reviews/{review_id}', summary='读取AI复审结果', response_model=AuditResponse)
async def ai_review_result(claim_id: int, review_id: int, db: Db, user: Viewer) -> dict:
    return await reception_ai.get_result(db,user,claim_id,review_id)


@router.post('/{claim_id}/ai-reviews/{review_id}/decisions', summary='记录AI复审汇总问题处理', response_model=ClaimDetail)
async def ai_review_decision(claim_id: int, review_id: int, payload: Decision, db: Db, user: Editor) -> dict:
    claim = await service.get(db, user, claim_id, payload.version)
    audit = await reception_ai.latest_valid(db, user, claim, for_decision=True)
    if audit.id != review_id:
        from backend.services.menu_recognition import MenuError
        raise MenuError('AI_REVIEW_STALE', '请选择最新AI复审结果', 409)
    return await service.decide(db, user, claim_id, payload)


@router.get('/{claim_id}/ai-review-jobs', summary='读取最近一次AI复审任务', response_model=JobResponse | None)
async def latest_ai_review_job(claim_id: int, db: Db, user: Viewer) -> ReceptionAIJob | None:
    return await reception_ai.latest_job(db,user,claim_id)
