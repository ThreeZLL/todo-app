from __future__ import annotations

import asyncio
import logging
import mimetypes
from pathlib import Path
from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse, HTMLResponse
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.v1.endpoints.todos import _convert_doc_to_html, _extract_excel_images
from backend.core.config import settings
from backend.core.database import get_db
from backend.core.permissions import require_permission
from backend.core.uploads import read_validated_upload, ensure_upload_path
from backend.services.spreadsheet_preview import SpreadsheetPreviewTooLarge, preview_spreadsheet
from backend.crud import digital_project as project_crud
from backend.crud import digital_project_outcome as outcome_crud
from backend.models.user import User
from backend.schemas.digital_project_outcome import (
    DigitalProjectOutcomeAttachmentResponse,
    DigitalProjectOutcomeCreate,
    DigitalProjectOutcomeReorderItem,
    DigitalProjectOutcomeResponse,
    DigitalProjectOutcomeUpdate,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/digital-project-outcomes", tags=["项目建设成效"])
DbDep = Annotated[AsyncSession, Depends(get_db)]
_DOC_CONVERSION_SEMAPHORE = asyncio.Semaphore(settings.max_conversion_concurrency)


def _assert_outcome_visible(outcome) -> None:
    if outcome is None or outcome.is_deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="项目建设成效不存在")


async def _ensure_active_unit(db: AsyncSession, unit_id: int) -> None:
    unit = await project_crud.get_construction_unit(db, unit_id)
    if unit is None or not unit.is_active:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="建设单位不存在或已停用")


@router.get("", summary="获取项目建设成效", response_model=list[DigitalProjectOutcomeResponse])
async def list_digital_project_outcomes(
    db: DbDep,
    _current_user: User = Depends(require_permission("digital_project_outcome:view")),
    construction_unit_id: int | None = Query(None, description="建设单位ID"),
    keyword: str | None = Query(None, description="项目名称/建设成效关键字"),
) -> list[DigitalProjectOutcomeResponse]:
    return await outcome_crud.list_digital_project_outcomes(
        db,
        construction_unit_id=construction_unit_id,
        keyword=keyword,
    )


@router.post("", summary="新建项目建设成效", response_model=DigitalProjectOutcomeResponse, status_code=status.HTTP_201_CREATED)
async def create_digital_project_outcome(
    data: DigitalProjectOutcomeCreate,
    db: DbDep,
    current_user: User = Depends(require_permission("digital_project_outcome:create")),
) -> DigitalProjectOutcomeResponse:
    await _ensure_active_unit(db, data.construction_unit_id)
    item = await outcome_crud.create_digital_project_outcome(db, data, current_user.id)
    await db.commit()
    refreshed = await outcome_crud.get_digital_project_outcome(db, item.id)
    _assert_outcome_visible(refreshed)
    return refreshed


@router.put("/{outcome_id}", summary="更新项目建设成效", response_model=DigitalProjectOutcomeResponse)
async def update_digital_project_outcome(
    outcome_id: int,
    data: DigitalProjectOutcomeUpdate,
    db: DbDep,
    _current_user: User = Depends(require_permission("digital_project_outcome:update")),
) -> DigitalProjectOutcomeResponse:
    item = await outcome_crud.get_digital_project_outcome(db, outcome_id)
    _assert_outcome_visible(item)
    if data.construction_unit_id is not None:
        await _ensure_active_unit(db, data.construction_unit_id)
    await outcome_crud.update_digital_project_outcome(db, item, data)
    await db.commit()
    refreshed = await outcome_crud.get_digital_project_outcome(db, outcome_id)
    _assert_outcome_visible(refreshed)
    return refreshed


@router.delete("/{outcome_id}", summary="删除项目建设成效", status_code=status.HTTP_204_NO_CONTENT)
async def delete_digital_project_outcome(
    outcome_id: int,
    db: DbDep,
    _current_user: User = Depends(require_permission("digital_project_outcome:delete")),
) -> None:
    item = await outcome_crud.get_digital_project_outcome(db, outcome_id)
    _assert_outcome_visible(item)
    await outcome_crud.soft_delete_digital_project_outcome(db, item)
    await db.commit()


@router.post("/reorder", summary="手动排序项目建设成效", status_code=status.HTTP_204_NO_CONTENT)
async def reorder_digital_project_outcomes(
    items: list[DigitalProjectOutcomeReorderItem],
    db: DbDep,
    _current_user: User = Depends(require_permission("digital_project_outcome:sort")),
) -> None:
    await outcome_crud.reorder_digital_project_outcomes(db, items)
    await db.commit()


@router.post(
    "/{outcome_id}/attachments",
    summary="上传项目建设成效附件",
    response_model=DigitalProjectOutcomeAttachmentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_outcome_attachment(
    outcome_id: int,
    db: DbDep,
    _current_user: User = Depends(require_permission("digital_project_outcome:attachment")),
    file: UploadFile = File(...),
) -> DigitalProjectOutcomeAttachmentResponse:
    outcome = await outcome_crud.get_digital_project_outcome(db, outcome_id)
    _assert_outcome_visible(outcome)
    if not file.filename:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="文件名不能为空")
    try:
        content, filename, _ext = await read_validated_upload(file, allowed_extensions={"pdf", "doc", "docx", "xls", "xlsx", "ppt", "pptx", "png", "jpg", "jpeg", "gif", "webp", "txt", "csv"})
        attachment = await outcome_crud.add_outcome_attachment(db, outcome_id, content, filename)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    await db.commit()
    await db.refresh(attachment)
    return attachment


@router.get("/{outcome_id}/attachments/{attachment_id}", summary="下载/预览项目建设成效附件")
async def get_outcome_attachment(
    outcome_id: int,
    attachment_id: int,
    db: DbDep,
    _current_user: User = Depends(require_permission("digital_project_outcome:view")),
    inline: bool = Query(False, description="是否内联预览"),
) -> FileResponse:
    outcome = await outcome_crud.get_digital_project_outcome(db, outcome_id)
    _assert_outcome_visible(outcome)
    attachment = await outcome_crud.get_outcome_attachment(db, attachment_id)
    if attachment is None or attachment.outcome_id != outcome_id:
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


@router.delete("/{outcome_id}/attachments/{attachment_id}", summary="删除项目建设成效附件", status_code=status.HTTP_204_NO_CONTENT)
async def delete_outcome_attachment(
    outcome_id: int,
    attachment_id: int,
    db: DbDep,
    _current_user: User = Depends(require_permission("digital_project_outcome:attachment")),
) -> None:
    outcome = await outcome_crud.get_digital_project_outcome(db, outcome_id)
    _assert_outcome_visible(outcome)
    attachment = await outcome_crud.get_outcome_attachment(db, attachment_id)
    if attachment is None or attachment.outcome_id != outcome_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="附件不存在")
    await outcome_crud.soft_delete_outcome_attachment(db, attachment)
    await db.commit()


@router.get("/{outcome_id}/attachments/{attachment_id}/doc-html", summary="预览 .doc 项目建设成效附件")
async def preview_outcome_doc_as_html(
    outcome_id: int,
    attachment_id: int,
    db: DbDep,
    _current_user: User = Depends(require_permission("digital_project_outcome:view")),
) -> HTMLResponse:
    outcome = await outcome_crud.get_digital_project_outcome(db, outcome_id)
    _assert_outcome_visible(outcome)
    attachment = await outcome_crud.get_outcome_attachment(db, attachment_id)
    if attachment is None or attachment.outcome_id != outcome_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="附件不存在")
    if attachment.file_type.lower() != "doc":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="仅支持 .doc 格式")
    try:
        async with _DOC_CONVERSION_SEMAPHORE:
            html = await asyncio.to_thread(_convert_doc_to_html, attachment.file_path)
        return HTMLResponse(content=html)
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="内部处理失败") from exc


@router.get("/{outcome_id}/attachments/{attachment_id}/excel-images", summary="提取项目建设成效 Excel 附件图片")
async def get_outcome_excel_images(
    outcome_id: int,
    attachment_id: int,
    db: DbDep,
    _current_user: User = Depends(require_permission("digital_project_outcome:view")),
) -> dict:
    outcome = await outcome_crud.get_digital_project_outcome(db, outcome_id)
    _assert_outcome_visible(outcome)
    attachment = await outcome_crud.get_outcome_attachment(db, attachment_id)
    if attachment is None or attachment.outcome_id != outcome_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="附件不存在")
    if attachment.file_type.lower() != "xlsx":
        return {"sheetImages": {}, "unplaced": []}
    try:
        return await asyncio.to_thread(_extract_excel_images, attachment.file_path)
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="内部处理失败") from exc

@router.get("/{outcome_id}/attachments/{attachment_id}/excel-preview", summary="Excel 安全预览")
async def preview_excel_attachment(outcome_id: int, attachment_id: int, db: DbDep, _current_user: User = Depends(require_permission("digital_project_outcome:view"))) -> dict:
    attachment = await outcome_crud.get_outcome_attachment(db, attachment_id)
    if attachment is None or attachment.outcome_id != outcome_id:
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