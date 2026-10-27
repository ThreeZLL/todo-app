from __future__ import annotations

import asyncio
import logging
import json
import mimetypes
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Annotated
from urllib.parse import quote

import httpx
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse, HTMLResponse
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.v1.endpoints.todos import _convert_doc_to_html, _extract_excel_images
from backend.core.config import settings
from backend.core.database import get_db
from backend.core.deps import get_current_user
from backend.core.permissions import require_permission
from backend.core.uploads import read_validated_upload, ensure_upload_path
from backend.services.spreadsheet_preview import SpreadsheetPreviewTooLarge, preview_spreadsheet
from backend.crud import digital_project as project_crud
from backend.models.user import User
from backend.schemas.digital_project import (
    ConstructionUnitCreate,
    ConstructionUnitResponse,
    ConstructionUnitUpdate,
    DigitalProjectAttachmentResponse,
    DigitalProjectCreate,
    DigitalProjectReorderItem,
    DigitalProjectResponse,
    DigitalProjectStatisticsCompany,
    DigitalProjectStatisticsResponse,
    DigitalProjectStatisticsSummaryRequest,
    DigitalProjectStatisticsSummaryResponse,
    DigitalProjectStatisticsTotal,
    DigitalProjectStatisticsYear,
    DigitalProjectUpdate,
    ProjectProgressTypeCreate,
    ProjectProgressTypeResponse,
    ProjectProgressTypeUpdate,
    ProjectTypeCreate,
    ProjectTypeResponse,
    ProjectTypeUpdate,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/digital-projects", tags=["数字化转型工作"])
unit_router = APIRouter(prefix="/api/v1/construction-units", tags=["建设单位字典"])
progress_router = APIRouter(prefix="/api/v1/project-progress-types", tags=["项目进度字典"])
type_router = APIRouter(prefix="/api/v1/project-types", tags=["项目类型字典"])
DbDep = Annotated[AsyncSession, Depends(get_db)]
_DOC_CONVERSION_SEMAPHORE = asyncio.Semaphore(settings.max_conversion_concurrency)


def _assert_project_visible(project) -> None:
    if project is None or project.is_deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="项目不存在")


async def _ensure_active_unit(db: AsyncSession, unit_id: int) -> None:
    unit = await project_crud.get_construction_unit(db, unit_id)
    if unit is None or not unit.is_active:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="建设单位不存在或已停用")


async def _ensure_active_progress_type(db: AsyncSession, progress_id: int | None) -> str | None:
    if progress_id is None:
        return None
    progress = await project_crud.get_project_progress_type(db, progress_id)
    if progress is None or not progress.is_active:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="项目进度不存在或已停用")
    return progress.name


async def _ensure_active_project_type(db: AsyncSession, type_id: int | None) -> None:
    if type_id is None:
        return
    project_type = await project_crud.get_project_type(db, type_id)
    if project_type is None or not project_type.is_active:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="项目类型不存在或已停用")


MONEY_QUANT = Decimal("0.01")
RATE_QUANT = Decimal("0.01")


def _to_money(value) -> Decimal:
    """转换为万元金额，空值按 0 处理。"""
    if value is None:
        return Decimal("0.00")
    return Decimal(str(value)).quantize(MONEY_QUANT, rounding=ROUND_HALF_UP)


def _saving_rate(saving_amount: Decimal, budget_amount: Decimal) -> Decimal | None:
    """计算节约率百分比，预算为 0 时返回空。"""
    if budget_amount <= 0:
        return None
    return ((saving_amount / budget_amount) * Decimal("100")).quantize(RATE_QUANT, rounding=ROUND_HALF_UP)


def _project_progress_name(project) -> str:
    """兼容字典进度和历史文本进度。"""
    if project.project_progress_type is not None:
        return project.project_progress_type.name or ""
    return project.project_progress or ""


def _is_completed_project(project) -> bool:
    """项目进度为已交工时视为完成。"""
    return _project_progress_name(project).strip() == "已交工"


def _build_project_statistics(projects: list, start_year: int, end_year: int) -> DigitalProjectStatisticsResponse:
    """按年度区间汇总项目启动、完成、金额和建设单位分项。"""
    year_map = {
        year: DigitalProjectStatisticsYear(year=year)
        for year in range(start_year, end_year + 1)
    }
    company_map: dict[int, tuple[int, DigitalProjectStatisticsCompany]] = {}

    def get_company_row(project) -> DigitalProjectStatisticsCompany:
        unit = project.construction_unit
        unit_id = project.construction_unit_id
        unit_name = unit.name if unit is not None else "未指定建设单位"
        sort_order = unit.sort_order if unit is not None else 0
        if unit_id not in company_map:
            company_map[unit_id] = (
                sort_order,
                DigitalProjectStatisticsCompany(
                    construction_unit_id=unit_id,
                    construction_unit_name=unit_name,
                ),
            )
        return company_map[unit_id][1]

    for project in projects:
        if project.start_date and start_year <= project.start_date.year <= end_year:
            budget_amount = _to_money(project.budget_amount)
            contract_amount = _to_money(project.contract_amount)

            row = year_map[project.start_date.year]
            row.started_count += 1
            row.budget_amount += budget_amount
            row.contract_amount += contract_amount

            company_row = get_company_row(project)
            company_row.started_count += 1
            company_row.budget_amount += budget_amount
            company_row.contract_amount += contract_amount

        if _is_completed_project(project) and project.end_date and start_year <= project.end_date.year <= end_year:
            year_map[project.end_date.year].completed_count += 1
            get_company_row(project).completed_count += 1

    total = DigitalProjectStatisticsTotal(start_year=start_year, end_year=end_year)
    for row in year_map.values():
        row.saving_amount = (row.budget_amount - row.contract_amount).quantize(MONEY_QUANT, rounding=ROUND_HALF_UP)
        row.saving_rate = _saving_rate(row.saving_amount, row.budget_amount)
        total.started_count += row.started_count
        total.completed_count += row.completed_count
        total.budget_amount += row.budget_amount
        total.contract_amount += row.contract_amount

    company_items = sorted(company_map.values(), key=lambda item: (item[0], item[1].construction_unit_name))
    companies: list[DigitalProjectStatisticsCompany] = []
    for _sort_order, company in company_items:
        company.budget_amount = company.budget_amount.quantize(MONEY_QUANT, rounding=ROUND_HALF_UP)
        company.contract_amount = company.contract_amount.quantize(MONEY_QUANT, rounding=ROUND_HALF_UP)
        company.saving_amount = (company.budget_amount - company.contract_amount).quantize(
            MONEY_QUANT,
            rounding=ROUND_HALF_UP,
        )
        company.saving_rate = _saving_rate(company.saving_amount, company.budget_amount)
        if (
            company.started_count > 0
            or company.completed_count > 0
            or company.budget_amount > 0
            or company.contract_amount > 0
        ):
            companies.append(company)

    total.budget_amount = total.budget_amount.quantize(MONEY_QUANT, rounding=ROUND_HALF_UP)
    total.contract_amount = total.contract_amount.quantize(MONEY_QUANT, rounding=ROUND_HALF_UP)
    total.saving_amount = (total.budget_amount - total.contract_amount).quantize(MONEY_QUANT, rounding=ROUND_HALF_UP)
    total.saving_rate = _saving_rate(total.saving_amount, total.budget_amount)
    return DigitalProjectStatisticsResponse(total=total, years=list(year_map.values()), companies=companies)

def _ensure_item_exists(item, detail: str) -> None:
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=detail)


@unit_router.get("", summary="获取建设单位字典", response_model=list[ConstructionUnitResponse])
async def list_construction_units(
    db: DbDep,
    _current_user: User = Depends(require_permission("digital_project:view")),
    include_inactive: bool = Query(False, description="是否包含停用项"),
) -> list[ConstructionUnitResponse]:
    """获取项目建设情况使用的建设单位字典。"""
    return await project_crud.get_construction_units(db, include_inactive=include_inactive)


@unit_router.post("", summary="新增建设单位", response_model=ConstructionUnitResponse, status_code=status.HTTP_201_CREATED)
async def create_construction_unit(
    data: ConstructionUnitCreate,
    db: DbDep,
    _current_user: User = Depends(require_permission("dictionary:manage")),
) -> ConstructionUnitResponse:
    exists = await project_crud.get_construction_unit_by_name(db, data.name)
    if exists is not None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="名称已存在")
    item = await project_crud.create_construction_unit(db, data)
    await db.commit()
    await db.refresh(item)
    return item


@unit_router.put("/{unit_id}", summary="编辑建设单位", response_model=ConstructionUnitResponse)
async def update_construction_unit(
    unit_id: int,
    data: ConstructionUnitUpdate,
    db: DbDep,
    _current_user: User = Depends(require_permission("dictionary:manage")),
) -> ConstructionUnitResponse:
    item = await project_crud.get_construction_unit(db, unit_id)
    _ensure_item_exists(item, "字典项不存在")
    if data.name is not None:
        exists = await project_crud.get_construction_unit_by_name(db, data.name)
        if exists is not None and exists.id != unit_id:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="名称已存在")
    item = await project_crud.update_construction_unit(db, item, data)
    await db.commit()
    await db.refresh(item)
    return item


@unit_router.delete("/{unit_id}", summary="删除建设单位", status_code=status.HTTP_204_NO_CONTENT)
async def delete_construction_unit(
    unit_id: int,
    db: DbDep,
    _current_user: User = Depends(require_permission("dictionary:manage")),
) -> None:
    item = await project_crud.get_construction_unit(db, unit_id)
    _ensure_item_exists(item, "字典项不存在")
    if await project_crud.is_construction_unit_used(db, unit_id):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="该字典项已被业务引用，请停用而不是删除")
    await project_crud.delete_construction_unit(db, item)
    await db.commit()


@progress_router.get("", summary="获取项目进度字典", response_model=list[ProjectProgressTypeResponse])
async def list_project_progress_types(
    db: DbDep,
    _current_user: User = Depends(require_permission("digital_project:view")),
    include_inactive: bool = Query(False, description="是否包含停用项"),
) -> list[ProjectProgressTypeResponse]:
    return await project_crud.get_project_progress_types(db, include_inactive=include_inactive)


@progress_router.post("", summary="新增项目进度", response_model=ProjectProgressTypeResponse, status_code=status.HTTP_201_CREATED)
async def create_project_progress_type(
    data: ProjectProgressTypeCreate,
    db: DbDep,
    _current_user: User = Depends(require_permission("dictionary:manage")),
) -> ProjectProgressTypeResponse:
    exists = await project_crud.get_project_progress_type_by_name(db, data.name)
    if exists is not None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="名称已存在")
    item = await project_crud.create_project_progress_type(db, data)
    await db.commit()
    await db.refresh(item)
    return item


@progress_router.put("/{progress_id}", summary="编辑项目进度", response_model=ProjectProgressTypeResponse)
async def update_project_progress_type(
    progress_id: int,
    data: ProjectProgressTypeUpdate,
    db: DbDep,
    _current_user: User = Depends(require_permission("dictionary:manage")),
) -> ProjectProgressTypeResponse:
    item = await project_crud.get_project_progress_type(db, progress_id)
    _ensure_item_exists(item, "字典项不存在")
    if data.name is not None:
        exists = await project_crud.get_project_progress_type_by_name(db, data.name)
        if exists is not None and exists.id != progress_id:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="名称已存在")
    item = await project_crud.update_project_progress_type(db, item, data)
    await db.commit()
    await db.refresh(item)
    return item


@progress_router.delete("/{progress_id}", summary="删除项目进度", status_code=status.HTTP_204_NO_CONTENT)
async def delete_project_progress_type(
    progress_id: int,
    db: DbDep,
    _current_user: User = Depends(require_permission("dictionary:manage")),
) -> None:
    item = await project_crud.get_project_progress_type(db, progress_id)
    _ensure_item_exists(item, "字典项不存在")
    if await project_crud.is_project_progress_type_used(db, progress_id):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="该字典项已被业务引用，请停用而不是删除")
    await project_crud.delete_project_progress_type(db, item)
    await db.commit()


@type_router.get("", summary="获取项目类型字典", response_model=list[ProjectTypeResponse])
async def list_project_types(
    db: DbDep,
    _current_user: User = Depends(require_permission("digital_project:view")),
    include_inactive: bool = Query(False, description="是否包含停用项"),
) -> list[ProjectTypeResponse]:
    return await project_crud.get_project_types(db, include_inactive=include_inactive)


@type_router.post("", summary="新增项目类型", response_model=ProjectTypeResponse, status_code=status.HTTP_201_CREATED)
async def create_project_type(
    data: ProjectTypeCreate,
    db: DbDep,
    _current_user: User = Depends(require_permission("dictionary:manage")),
) -> ProjectTypeResponse:
    exists = await project_crud.get_project_type_by_name(db, data.name)
    if exists is not None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="名称已存在")
    item = await project_crud.create_project_type(db, data)
    await db.commit()
    await db.refresh(item)
    return item


@type_router.put("/{type_id}", summary="编辑项目类型", response_model=ProjectTypeResponse)
async def update_project_type(
    type_id: int,
    data: ProjectTypeUpdate,
    db: DbDep,
    _current_user: User = Depends(require_permission("dictionary:manage")),
) -> ProjectTypeResponse:
    item = await project_crud.get_project_type(db, type_id)
    _ensure_item_exists(item, "字典项不存在")
    if data.name is not None:
        exists = await project_crud.get_project_type_by_name(db, data.name)
        if exists is not None and exists.id != type_id:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="名称已存在")
    item = await project_crud.update_project_type(db, item, data)
    await db.commit()
    await db.refresh(item)
    return item


@type_router.delete("/{type_id}", summary="删除项目类型", status_code=status.HTTP_204_NO_CONTENT)
async def delete_project_type(
    type_id: int,
    db: DbDep,
    _current_user: User = Depends(require_permission("dictionary:manage")),
) -> None:
    item = await project_crud.get_project_type(db, type_id)
    _ensure_item_exists(item, "字典项不存在")
    if await project_crud.is_project_type_used(db, type_id):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="该字典项已被业务引用，请停用而不是删除")
    await project_crud.delete_project_type(db, item)
    await db.commit()


@router.get("/statistics", summary="获取年度项目统计", response_model=DigitalProjectStatisticsResponse)
async def get_digital_project_statistics(
    db: DbDep,
    _current_user: User = Depends(require_permission("digital_project:view")),
    start_year: int = Query(..., ge=1900, le=2100, description="开始年份"),
    end_year: int = Query(..., ge=1900, le=2100, description="结束年份"),
) -> DigitalProjectStatisticsResponse:
    """按年份区间统计项目启动、完成、预算、合同和节约情况。"""
    if start_year > end_year:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="开始年份不能大于结束年份")
    projects = await project_crud.list_digital_projects(db)
    return _build_project_statistics(projects, start_year, end_year)


@router.post("/statistics/summary", summary="AI 生成项目统计汇报文案", response_model=DigitalProjectStatisticsSummaryResponse)
async def generate_project_statistics_summary(
    body: DigitalProjectStatisticsSummaryRequest,
    _current_user: User = Depends(require_permission("digital_project:view")),
) -> DigitalProjectStatisticsSummaryResponse:
    """调用 DeepSeek API，基于项目统计数据生成汇报文案。"""
    if not settings.deepseek_api_key:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="DeepSeek API Key 未配置")

    default_prompt = """请根据以下项目年度统计数据生成一段中文政企汇报风格文案。
要求：
1. 数字必须严格使用提供的数据，不得编造未提供的信息。
2. 表述简洁正式，适合作为年度数字化项目建设汇报材料。
3. 需要体现总体启动项目数、完成项目数、规划投资/预算金额、合同金额、节约金额和节约率。
4. 如果 statistics.companies 有数据，必须补充各公司启动项目数、完成项目数、规划投资/预算金额、合同金额、节约金额和节约率，且各公司分项独立成行。
5. 公司分项只能使用 statistics.companies 中的数据，不得编造公司、项目数或金额。
6. 不要提及“纳入靖江港预算”等未提供口径。"""
    user_instruction = body.custom_prompt.strip() if body.custom_prompt else default_prompt
    stats_json = json.dumps(body.statistics.model_dump(mode="json"), ensure_ascii=False, indent=2)
    prompt = f"{user_instruction}\n\n项目统计数据如下：\n{stats_json}"
    payload = {
        "model": "deepseek-chat",
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.4,
        "max_tokens": 1000,
    }

    try:
        async with httpx.AsyncClient(timeout=60) as client:
            resp = await client.post(
                settings.deepseek_api_url,
                json=payload,
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {settings.deepseek_api_key}",
                },
            )
            resp.raise_for_status()
            result = resp.json()
            summary = result["choices"][0]["message"]["content"]
            return DigitalProjectStatisticsSummaryResponse(summary=summary)
    except httpx.HTTPStatusError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="内部处理失败") from exc
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="内部处理失败") from exc

@router.get("", summary="获取项目建设情况", response_model=list[DigitalProjectResponse])
async def list_digital_projects(
    db: DbDep,
    _current_user: User = Depends(require_permission("digital_project:view")),
    construction_unit_id: int | None = Query(None, description="建设单位ID"),
    progress: int | None = Query(None, description="项目进度ID"),
    keyword: str | None = Query(None, description="项目名称或厂家模糊搜索关键字"),
    project_type_id: int | None = Query(None, ge=1, description="项目类型ID"),
    start_year: int | None = Query(None, ge=1, le=9999, description="项目开始年份（精确匹配）"),
    end_year: int | None = Query(None, ge=1, le=9999, description="项目结束年份（精确匹配）"),
) -> list[DigitalProjectResponse]:
    """按排序返回项目建设情况列表。"""
    return await project_crud.list_digital_projects(
        db,
        construction_unit_id=construction_unit_id,
        progress=progress,
        keyword=keyword,
        project_type_id=project_type_id,
        start_year=start_year,
        end_year=end_year,
    )


@router.post("", summary="新建项目建设情况", response_model=DigitalProjectResponse, status_code=status.HTTP_201_CREATED)
async def create_digital_project(
    data: DigitalProjectCreate,
    db: DbDep,
    current_user: User = Depends(require_permission("digital_project:create")),
) -> DigitalProjectResponse:
    """新建数字化转型项目建设情况。"""
    await _ensure_active_unit(db, data.construction_unit_id)
    await _ensure_active_project_type(db, data.project_type_id)
    progress_name = await _ensure_active_progress_type(db, data.project_progress_id)
    if progress_name is not None:
        data.project_progress = progress_name
    item = await project_crud.create_digital_project(db, data, current_user.id)
    await db.commit()
    refreshed = await project_crud.get_digital_project(db, item.id)
    _assert_project_visible(refreshed)
    return refreshed


@router.put("/{project_id}", summary="更新项目建设情况", response_model=DigitalProjectResponse)
async def update_digital_project(
    project_id: int,
    data: DigitalProjectUpdate,
    db: DbDep,
    _current_user: User = Depends(require_permission("digital_project:update")),
) -> DigitalProjectResponse:
    """更新数字化转型项目建设情况。"""
    item = await project_crud.get_digital_project(db, project_id)
    _assert_project_visible(item)
    if data.construction_unit_id is not None:
        await _ensure_active_unit(db, data.construction_unit_id)
    if data.project_type_id is not None:
        await _ensure_active_project_type(db, data.project_type_id)
    if data.project_progress_id is not None:
        data.project_progress = await _ensure_active_progress_type(db, data.project_progress_id)
    await project_crud.update_digital_project(db, item, data)
    await db.commit()
    refreshed = await project_crud.get_digital_project(db, project_id)
    _assert_project_visible(refreshed)
    return refreshed


@router.delete("/{project_id}", summary="删除项目建设情况", status_code=status.HTTP_204_NO_CONTENT)
async def delete_digital_project(
    project_id: int,
    db: DbDep,
    _current_user: User = Depends(require_permission("digital_project:delete")),
) -> None:
    """软删除项目建设情况，保留历史附件和数据。"""
    item = await project_crud.get_digital_project(db, project_id)
    _assert_project_visible(item)
    await project_crud.soft_delete_digital_project(db, item)
    await db.commit()


@router.post("/reorder", summary="手动排序项目", status_code=status.HTTP_204_NO_CONTENT)
async def reorder_digital_projects(
    items: list[DigitalProjectReorderItem],
    db: DbDep,
    _current_user: User = Depends(require_permission("digital_project:sort")),
) -> None:
    """按前端拖拽结果批量更新项目排序。"""
    await project_crud.reorder_digital_projects(db, items)
    await db.commit()


@router.post(
    "/{project_id}/attachments",
    summary="上传项目附件",
    response_model=DigitalProjectAttachmentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_project_attachment(
    project_id: int,
    db: DbDep,
    _current_user: User = Depends(require_permission("digital_project:attachment")),
    file: UploadFile = File(...),
) -> DigitalProjectAttachmentResponse:
    """为项目上传照片、PDF、Office 文档等附件。"""
    project = await project_crud.get_digital_project(db, project_id)
    _assert_project_visible(project)
    if not file.filename:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="文件名不能为空")
    try:
        content, filename, _ext = await read_validated_upload(file, allowed_extensions={"pdf", "doc", "docx", "xls", "xlsx", "ppt", "pptx", "png", "jpg", "jpeg", "gif", "webp", "txt", "csv"})
        attachment = await project_crud.add_project_attachment(db, project_id, content, filename)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    await db.commit()
    await db.refresh(attachment)
    return attachment


@router.get("/{project_id}/attachments/{attachment_id}", summary="下载/预览项目附件")
async def get_project_attachment(
    project_id: int,
    attachment_id: int,
    db: DbDep,
    _current_user: User = Depends(require_permission("digital_project:view")),
    inline: bool = Query(False, description="是否内联预览"),
) -> FileResponse:
    """下载或内联预览指定项目附件。"""
    project = await project_crud.get_digital_project(db, project_id)
    _assert_project_visible(project)
    attachment = await project_crud.get_project_attachment(db, attachment_id)
    if attachment is None or attachment.project_id != project_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="附件不存在")
    file_path = ensure_upload_path(attachment.file_path)
    if not file_path.exists() or not file_path.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="附件文件已丢失")

    mime_type = mimetypes.guess_type(attachment.file_name)[0] or "application/octet-stream"
    inline_types = {"application/pdf", "image/png", "image/jpeg", "image/gif", "image/webp"}
    disposition = "inline" if inline and mime_type in inline_types else "attachment"
    encoded_name = quote(attachment.file_name, safe="")
    safe_ascii = attachment.file_name.encode("ascii", errors="replace").decode("ascii")
    return FileResponse(
        path=str(file_path),
        media_type=mime_type,
        filename=attachment.file_name,
        headers={"Content-Disposition": f"{disposition}; filename=\"{safe_ascii}\"; filename*=UTF-8''{encoded_name}"},
    )


@router.delete("/{project_id}/attachments/{attachment_id}", summary="删除项目附件", status_code=status.HTTP_204_NO_CONTENT)
async def delete_project_attachment(
    project_id: int,
    attachment_id: int,
    db: DbDep,
    _current_user: User = Depends(require_permission("digital_project:attachment")),
) -> None:
    """软删除项目附件。"""
    project = await project_crud.get_digital_project(db, project_id)
    _assert_project_visible(project)
    attachment = await project_crud.get_project_attachment(db, attachment_id)
    if attachment is None or attachment.project_id != project_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="附件不存在")
    await project_crud.soft_delete_project_attachment(db, attachment)
    await db.commit()


@router.get("/{project_id}/attachments/{attachment_id}/doc-html", summary="预览 .doc 项目附件")
async def preview_project_doc_as_html(
    project_id: int,
    attachment_id: int,
    db: DbDep,
    _current_user: User = Depends(require_permission("digital_project:view")),
) -> HTMLResponse:
    """将 .doc 附件通过 Word COM 转成 HTML 供前端预览。"""
    project = await project_crud.get_digital_project(db, project_id)
    _assert_project_visible(project)
    attachment = await project_crud.get_project_attachment(db, attachment_id)
    if attachment is None or attachment.project_id != project_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="附件不存在")
    if attachment.file_type.lower() != "doc":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="仅支持 .doc 格式")
    try:
        async with _DOC_CONVERSION_SEMAPHORE:
            html = await asyncio.to_thread(_convert_doc_to_html, attachment.file_path)
        return HTMLResponse(content=html)
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="内部处理失败") from exc


@router.get("/{project_id}/attachments/{attachment_id}/excel-images", summary="提取项目 Excel 附件图片")
async def get_project_excel_images(
    project_id: int,
    attachment_id: int,
    db: DbDep,
    _current_user: User = Depends(require_permission("digital_project:view")),
) -> dict:
    """提取 xlsx 附件中的内嵌图片。"""
    project = await project_crud.get_digital_project(db, project_id)
    _assert_project_visible(project)
    attachment = await project_crud.get_project_attachment(db, attachment_id)
    if attachment is None or attachment.project_id != project_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="附件不存在")
    if attachment.file_type.lower() != "xlsx":
        return {"sheetImages": {}, "unplaced": []}
    try:
        return await asyncio.to_thread(_extract_excel_images, attachment.file_path)
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="内部处理失败") from exc






@router.get("/{project_id}/attachments/{attachment_id}/excel-preview", summary="Excel 安全预览")
async def preview_excel_attachment(project_id: int, attachment_id: int, db: DbDep, _current_user: User = Depends(require_permission("digital_project:view"))) -> dict:
    attachment = await project_crud.get_project_attachment(db, attachment_id)
    if attachment is None or attachment.project_id != project_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="附件不存在")
    extension = (attachment.file_type or "").lower()
    if extension not in {"xlsx", "xls", "csv"}:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="仅支持 Excel 或 CSV 预览")
    file_path = ensure_upload_path(attachment.file_path)
    if not file_path.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="附件文件不存在")
    try:
        result = await preview_spreadsheet(file_path, extension)
        if extension == "xlsx":
            result.update(await asyncio.to_thread(_extract_excel_images, str(file_path)))
        else:
            result.update({"sheetImages": {}, "unplaced": []})
        return result
    except SpreadsheetPreviewTooLarge as exc:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail="文件超过安全预览大小限制") from exc
    except TimeoutError as exc:
        raise HTTPException(status_code=status.HTTP_408_REQUEST_TIMEOUT, detail="预览处理超时") from exc
    except (ValueError, OSError) as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="文件无法解析") from exc
    except Exception as exc:
        logger.exception("Spreadsheet preview failed")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="预览处理失败") from exc
