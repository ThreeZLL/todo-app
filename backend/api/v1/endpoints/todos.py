"""Todos API 路由，遵循 RESTful 规范，使用 async/await + 依赖注入。"""

import asyncio
import mimetypes
import os
import tempfile
from pathlib import Path
from typing import Annotated
from urllib.parse import quote

import httpx
from fastapi import APIRouter, Depends, Form, HTTPException, UploadFile, status
from fastapi.responses import FileResponse, HTMLResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.config import settings
from backend.core.database import get_db
from backend.crud import todo as crud
from backend.models.todo import ProgressLog
from backend.schemas.todo import (
    APIResponse,
    AttachmentReorderItem,
    AttachmentResponse,
    ProgressLogCreate,
    ProgressLogResponse,
    ProgressLogUpdate,
    ReorderItem,
    TodoCreate,
    TodoResponse,
    TodoUpdate,
    WeeklyReportResponse,
    WeeklySummaryRequest,
    WeeklySummaryResponse,
)

router = APIRouter(prefix="/api/v1/todos", tags=["待办事项"])

DbDep = Annotated[AsyncSession, Depends(get_db)]


async def _ensure_log(db: AsyncSession, todo_id: int, log_id: int) -> None:
    """校验进度日志存在且属于指定任务。

    Args:
        db: 异步数据库会话。
        todo_id: 任务 ID。
        log_id: 进度日志 ID。

    Raises:
        HTTPException: 日志不存在时抛出 404。
    """
    result = await db.execute(
        select(ProgressLog.id).where(
            ProgressLog.id == log_id,
            ProgressLog.todo_id == todo_id,
        )
    )
    if result.scalar_one_or_none() is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"进度日志 {log_id} 不存在",
        )


@router.get(
    "",
    response_model=list[TodoResponse],
    summary="获取所有待办事项",
    description="返回所有待办事项列表，含进度日志，按优先级和创建时间排序。",
)
async def get_todos(db: DbDep) -> list[TodoResponse]:
    """查询所有待办事项。"""
    todos = await crud.get_all_todos(db)
    return todos


@router.post(
    "",
    response_model=TodoResponse,
    status_code=status.HTTP_201_CREATED,
    summary="创建待办事项",
    description="创建新的待办事项，初始状态为 pending。",
)
async def create_todo(data: TodoCreate, db: DbDep) -> TodoResponse:
    """创建新待办事项。"""
    return await crud.create_todo(db, data)


@router.put(
    "/{todo_id}",
    response_model=TodoResponse,
    summary="更新待办事项",
    description="按字段部分更新待办事项，未传字段保持不变。",
    responses={404: {"model": APIResponse}},
)
async def update_todo(todo_id: int, data: TodoUpdate, db: DbDep) -> TodoResponse:
    """更新指定待办事项，返回更新后的完整对象。"""
    todo = await crud.update_todo(db, todo_id, data)
    if todo is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"待办事项 {todo_id} 不存在",
        )
    return todo


@router.delete(
    "/{todo_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="删除待办事项",
    description="删除指定待办事项及其所有进度日志。",
    responses={404: {"model": APIResponse}},
)
async def delete_todo(todo_id: int, db: DbDep) -> None:
    """删除指定待办事项。"""
    deleted = await crud.delete_todo(db, todo_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"待办事项 {todo_id} 不存在",
        )


@router.post(
    "/reorder",
    response_model=APIResponse,
    summary="批量更新排序优先级",
    description="根据拖拽结果批量更新待办事项的 priority 字段。",
)
async def reorder_todos(items: list[ReorderItem], db: DbDep) -> APIResponse:
    """批量更新任务优先级。"""
    await crud.reorder_todos(db, items)
    return APIResponse(success=True, message="排序已保存")


@router.post(
    "/{todo_id}/progress",
    response_model=ProgressLogResponse,
    status_code=status.HTTP_201_CREATED,
    summary="添加任务进度日志",
    description="为指定待办事项新增一条进度日志，可同时上传多个附件。",
    responses={404: {"model": APIResponse}},
)
async def add_progress(
    todo_id: int,
    db: DbDep,
    content: str = Form(..., description="进度内容"),
    files: list[UploadFile] = [],
) -> ProgressLogResponse:
    """为指定 Todo 添加进度日志，可附上传多个文件。"""
    file_list: list[tuple[bytes, str]] = []
    for f in files:
        if f and f.filename:
            file_list.append((await f.read(), f.filename))
    try:
        log = await crud.add_progress_log(
            db, todo_id, ProgressLogCreate(content=content),
            files=file_list if file_list else None,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) from e
    if log is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"待办事项 {todo_id} 不存在",
        )
    return log


@router.put(
    "/{todo_id}/progress/{log_id}",
    response_model=ProgressLogResponse,
    summary="更新任务进度日志",
    description="修改指定进度日志的内容，可同时追加新附件。",
    responses={404: {"model": APIResponse}},
)
async def update_progress(
    todo_id: int,
    log_id: int,
    db: DbDep,
    content: str = Form(..., description="进度内容"),
    files: list[UploadFile] = [],
) -> ProgressLogResponse:
    """更新指定进度日志，可追加多个新附件。"""
    file_list: list[tuple[bytes, str]] = []
    for f in files:
        if f and f.filename:
            file_list.append((await f.read(), f.filename))
    try:
        log = await crud.update_progress_log(
            db, log_id, ProgressLogUpdate(content=content),
            new_files=file_list if file_list else None,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) from e
    if log is None or log.todo_id != todo_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"进度日志 {log_id} 不存在",
        )
    return log


@router.delete(
    "/{todo_id}/progress/{log_id}/attachments/{attachment_id}",
    response_model=APIResponse,
    summary="删除单个附件",
    description="软删除指定附件（标记为已删除，不删除物理文件，前端不再显示）。",
    responses={404: {"model": APIResponse}},
)
async def delete_attachment(
    todo_id: int, log_id: int, attachment_id: int, db: DbDep
) -> APIResponse:
    """删除单个附件。"""
    deleted = await crud.delete_progress_log_attachment(db, attachment_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"附件 {attachment_id} 不存在",
        )
    return APIResponse(success=True, message="附件已删除")


@router.post(
    "/{todo_id}/progress/{log_id}/attachments/reorder",
    response_model=APIResponse,
    summary="附件拖拽排序",
    description="批量更新同一进度日志内附件的 sort_order 字段。",
)
async def reorder_attachments(
    todo_id: int, log_id: int, items: list[AttachmentReorderItem], db: DbDep
) -> APIResponse:
    """批量更新附件排序。"""
    await _ensure_log(db, todo_id, log_id)
    await crud.reorder_attachments(db, log_id, items)
    return APIResponse(success=True, message="附件排序已保存")


@router.get(
    "/{todo_id}/progress/{log_id}/attachments/{attachment_id}",
    summary="下载/预览附件",
    description="下载或内联预览指定附件。",
    responses={404: {"model": APIResponse}},
)
async def get_attachment(
    todo_id: int,
    log_id: int,
    attachment_id: int,
    db: DbDep,
    inline: bool = False,
) -> FileResponse:
    """返回附件文件，inline=True 时尝试浏览器内联预览。"""
    att = await crud.get_attachment(db, attachment_id)
    if att is None or att.log_id != log_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="附件不存在")
    file_path = Path(att.file_path)
    if not file_path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="附件文件已丢失")
    mime_type, _ = mimetypes.guess_type(str(file_path))
    mime_type = mime_type or "application/octet-stream"
    inline_types = {"application/pdf", "image/png", "image/jpeg", "image/gif", "image/webp"}
    disposition = "inline" if (inline and mime_type in inline_types) else "attachment"
    display_name = att.file_name
    # RFC 5987 编码，支持中文文件名（filename* 优先，filename 属于 fallback）
    encoded_name = quote(display_name, safe='')
    safe_ascii = display_name.encode('ascii', errors='replace').decode('ascii')
    content_disposition = (
        f"{disposition}; filename=\"{safe_ascii}\"; filename*=UTF-8''{encoded_name}"
    )
    return FileResponse(
        path=str(file_path),
        media_type=mime_type,
        filename=display_name,
        headers={"Content-Disposition": content_disposition},
    )


def _convert_doc_to_html(file_path: str) -> str:
    """使用 Word COM 将 .doc 转换为 HTML。

    Args:
        file_path: .doc 文件绝对路径。

    Returns:
        转换后的 HTML 字符串。

    Raises:
        RuntimeError: Word 转换失败。
    """
    import re
    import shutil
    import pythoncom
    import win32com.client

    pythoncom.CoInitialize()
    word = None
    doc = None
    tmpdir = None
    try:
        word = win32com.client.Dispatch("Word.Application")
        word.Visible = False
        abs_path = os.path.abspath(file_path)
        doc = word.Documents.Open(abs_path)
        tmpdir = tempfile.mkdtemp()
        html_path = os.path.join(tmpdir, "preview.html")
        # 尝试用 SaveAs2 指定 UTF-8 编码，旧版 Word 回退到 SaveAs
        try:
            doc.SaveAs2(html_path, FileFormat=10, Encoding=65001)  # 65001 = UTF-8
        except Exception:
            doc.SaveAs(html_path, FileFormat=10)  # 10 = wdFormatHTML
        # 先关闭文档释放文件锁，再读取 HTML
        doc.Close(False)
        doc = None
        # 以字节读取，自动检测编码
        with open(html_path, "rb") as f:
            raw = f.read()
        # Word 可能使用非标准编码名，需映射为 Python 可识别的名称
        encoding_aliases = {
            'x-cp20936': 'gbk',       # 简体中文 GBK (Windows 别名)
            'x-cp20932': 'shift_jis',  # 日文
            'x-euc-cn': 'gb2312',
            'x-mac-chinesetrad': 'big5',
            'x-mac-chinesesimp': 'gb2312',
            'csiso58gb231280': 'gb2312',
            'iso-8859-1': 'latin-1',
            'us-ascii': 'ascii',
        }
        charset_match = re.search(rb'charset=["\']?\s*([\w-]+)', raw, re.IGNORECASE)
        if charset_match:
            detected = charset_match.group(1).decode('ascii', errors='ignore').lower()
            encoding = encoding_aliases.get(detected, detected)
        else:
            encoding = 'utf-8'
        # 尝试用检测到的编码解码，失败则依次尝试 UTF-8 → GBK → latin-1
        for enc in [encoding, 'utf-8', 'gbk', 'latin-1']:
            try:
                html = raw.decode(enc)
                break
            except (UnicodeDecodeError, LookupError):
                continue
        else:
            html = raw.decode('utf-8', errors='ignore')
        return html
    finally:
        if doc:
            doc.Close(False)
        if word:
            word.Quit()
        pythoncom.CoUninitialize()
        if tmpdir:
            shutil.rmtree(tmpdir, ignore_errors=True)


@router.get(
    "/{todo_id}/progress/{log_id}/attachments/{attachment_id}/doc-html",
    summary="预览 .doc 文件（转换为 HTML）",
    description="将 .doc 文件通过 Word COM 转换为 HTML，用于前端在线预览。",
    responses={404: {"model": APIResponse}, 400: {"model": APIResponse}},
)
async def preview_doc_as_html(
    todo_id: int,
    log_id: int,
    attachment_id: int,
    db: DbDep,
) -> HTMLResponse:
    """将 .doc 文件转换为 HTML 返回。"""
    att = await crud.get_attachment(db, attachment_id)
    if att is None or att.log_id != log_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="附件不存在"
        )
    file_path = Path(att.file_path)
    if not file_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="附件文件已丢失"
        )
    if not att.file_name.lower().endswith(".doc"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="仅支持 .doc 格式"
        )
    try:
        html = await asyncio.to_thread(_convert_doc_to_html, str(file_path))
        return HTMLResponse(content=html)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"文档转换失败：{e}",
        ) from e


def _extract_excel_images(file_path: str) -> dict:
    """从 xlsx 提取图片及其位置信息。

    支持两种定位方式：
    1. WPS DISPIMG 公式（通过 cellimages.xml 映射 ID 到 media）
    2. 标准 Excel drawing 锗点（通过 drawing XML 获取行列）

    Args:
        file_path: xlsx 文件绝对路径。

    Returns:
        {"sheetImages": {"0": [{name, dataUrl, row, col}]}, "unplaced": [...]}
    """
    import base64
    import re
    import xml.etree.ElementTree as ET
    import zipfile
    from io import BytesIO

    from PIL import Image

    img_exts = {'.png', '.jpg', '.jpeg', '.gif', '.webp', '.bmp', '.emf', '.wmf'}
    mime_map = {
        '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg',
        '.gif': 'image/gif', '.webp': 'image/webp', '.bmp': 'image/bmp',
    }
    R_NS = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'
    sheet_images: dict[int, list[dict]] = {}
    unplaced: list[dict] = []
    placed_paths: set[str] = set()

    def to_data_url(raw: bytes, ext: str) -> str | None:
        """转换为 base64 dataUrl，EMF/WMF 转 PNG。"""
        if ext in ('.emf', '.wmf'):
            try:
                img = Image.open(BytesIO(raw))
                buf = BytesIO()
                img.save(buf, format='PNG')
                raw = buf.getvalue()
                ext = '.png'
            except Exception:
                return None
        mime = mime_map.get(ext, 'image/png')
        return f'data:{mime};base64,{base64.b64encode(raw).decode()}'

    def col_letters_to_idx(letters: str) -> int:
        """A→0, B→1, Z→25, AA→26。"""
        n = 0
        for ch in letters:
            n = n * 26 + (ord(ch) - ord('A') + 1)
        return n - 1

    with zipfile.ZipFile(file_path, 'r') as zf:
        all_files = zf.namelist()

        # === 1. WPS DISPIMG: cellimages.xml 映射 ID → media 路径 ===
        dispimg_id_to_media: dict[str, str] = {}
        if 'xl/cellimages.xml' in all_files:
            rid_to_target: dict[str, str] = {}
            rels_path = 'xl/_rels/cellimages.xml.rels'
            if rels_path in all_files:
                rels_tree = ET.fromstring(zf.read(rels_path))
                for rel in rels_tree:
                    rid = rel.get('Id', '')
                    target = rel.get('Target', '')
                    if rid and target:
                        if not target.startswith('xl/'):
                            target = 'xl/' + target
                        rid_to_target[rid] = target
            ci_tree = ET.fromstring(zf.read('xl/cellimages.xml'))
            # 遍历 cellImage 元素，在每个元素内同时查找 cNvPr(name) 和 blip(embed)
            for cell_image in ci_tree.iter():
                if not cell_image.tag.endswith('cellImage'):
                    continue
                dispimg_id = None
                embed = None
                for sub in cell_image.iter():
                    if sub.tag.endswith('cNvPr'):
                        dispimg_id = sub.get('name', '')
                    elif sub.tag.endswith('blip'):
                        embed = sub.get(R_NS + 'embed')
                if dispimg_id and embed and embed in rid_to_target:
                    dispimg_id_to_media[dispimg_id] = rid_to_target[embed]

        # === 2. 解析 workbook.xml 获取正确的 sheet 顺序（与 xlsx.js 一致）===
        sheet_files: list[str] = []
        if 'xl/workbook.xml' in all_files and 'xl/_rels/workbook.xml.rels' in all_files:
            wb_rels_tree = ET.fromstring(zf.read('xl/_rels/workbook.xml.rels'))
            rid_to_sheet: dict[str, str] = {}
            for rel in wb_rels_tree:
                if 'worksheet' in rel.get('Type', ''):
                    rid = rel.get('Id', '')
                    target = rel.get('Target', '')
                    if not target.startswith('xl/'):
                        target = 'xl/' + target
                    rid_to_sheet[rid] = target
            wb_tree = ET.fromstring(zf.read('xl/workbook.xml'))
            for sheet_elem in wb_tree.iter():
                if not sheet_elem.tag.endswith('sheet'):
                    continue
                rid = sheet_elem.get(R_NS + 'id', '')
                sheet_path = rid_to_sheet.get(rid)
                if sheet_path and sheet_path in all_files:
                    sheet_files.append(sheet_path)
        if not sheet_files:
            sheet_files = sorted(
                f for f in all_files
                if re.match(r'xl/worksheets/sheet\d+\.xml$', f)
            )
        for sheet_idx, sheet_file in enumerate(sheet_files):
            sheet_tree = ET.fromstring(zf.read(sheet_file))
            for cell_elem in sheet_tree.iter():
                if not cell_elem.tag.endswith('c'):
                    continue
                cell_ref = cell_elem.get('r', '')
                if not cell_ref:
                    continue
                # 查找公式
                formula_text = ''
                for child in cell_elem:
                    if child.tag.endswith('f') and child.text:
                        formula_text = child.text
                        break
                if 'DISPIMG' not in formula_text:
                    continue
                match = re.search(r'DISPIMG\(["\']([^"\']+)', formula_text)
                if not match:
                    continue
                img_id = match.group(1)
                media_path = dispimg_id_to_media.get(img_id)
                if not media_path or media_path not in all_files:
                    continue
                raw = zf.read(media_path)
                ext = '.' + media_path.rsplit('.', 1)[-1].lower()
                data_url = to_data_url(raw, ext)
                if not data_url:
                    continue
                ref_match = re.match(r'([A-Z]+)(\d+)', cell_ref)
                if not ref_match:
                    continue
                row = int(ref_match.group(2)) - 1
                col = col_letters_to_idx(ref_match.group(1))
                sheet_images.setdefault(sheet_idx, []).append({
                    'name': media_path.rsplit('/', 1)[-1],
                    'dataUrl': data_url, 'row': row, 'col': col,
                })
                placed_paths.add(media_path)

        # === 3. 标准 drawing 锗点 ===
        for sheet_idx, sheet_file in enumerate(sheet_files):
            sheet_rels = sheet_file.replace(
                'xl/worksheets/', 'xl/worksheets/_rels/'
            ) + '.rels'
            if sheet_rels not in all_files:
                continue
            rels_tree = ET.fromstring(zf.read(sheet_rels))
            for rel in rels_tree:
                if 'drawing' not in rel.get('Type', ''):
                    continue
                target = rel.get('Target', '')
                dr_path = target if target.startswith('xl/') else 'xl/' + target
                if dr_path not in all_files:
                    continue
                # drawing rels
                dr_rels = dr_path.replace(
                    'xl/drawings/', 'xl/drawings/_rels/'
                ) + '.rels'
                rid_to_media: dict[str, str] = {}
                if dr_rels in all_files:
                    dr_rels_tree = ET.fromstring(zf.read(dr_rels))
                    for drel in dr_rels_tree:
                        if 'image' not in drel.get('Type', ''):
                            continue
                        rid = drel.get('Id', '')
                        tgt = drel.get('Target', '')
                        if tgt and not tgt.startswith('xl/'):
                            tgt = 'xl/' + tgt
                        rid_to_media[rid] = tgt
                # drawing XML
                dr_tree = ET.fromstring(zf.read(dr_path))
                for anchor in dr_tree:
                    if 'Anchor' not in anchor.tag:
                        continue
                    # 获取 from 位置
                    row = col = 0
                    for child in anchor:
                        if not child.tag.endswith('from'):
                            continue
                        for sub in child:
                            if sub.tag.endswith('col'):
                                col = int(sub.text or 0)
                            elif sub.tag.endswith('row'):
                                row = int(sub.text or 0)
                        break
                    # 获取 blip embed
                    embed = None
                    for sub in anchor.iter():
                        if sub.tag.endswith('blip'):
                            embed = sub.get(R_NS + 'embed')
                            break
                    if not embed or embed not in rid_to_media:
                        continue
                    media_path = rid_to_media[embed]
                    if media_path in placed_paths or media_path not in all_files:
                        continue
                    raw = zf.read(media_path)
                    ext = '.' + media_path.rsplit('.', 1)[-1].lower()
                    data_url = to_data_url(raw, ext)
                    if not data_url:
                        continue
                    sheet_images.setdefault(sheet_idx, []).append({
                        'name': media_path.rsplit('/', 1)[-1],
                        'dataUrl': data_url, 'row': row, 'col': col,
                    })
                    placed_paths.add(media_path)

        # === 4. 未定位的图片 ===
        for f in all_files:
            if not f.startswith('xl/media/') or zf.getinfo(f).is_dir():
                continue
            if f in placed_paths:
                continue
            ext = '.' + f.rsplit('.', 1)[-1].lower() if '.' in f else ''
            if ext not in img_exts:
                continue
            raw = zf.read(f)
            data_url = to_data_url(raw, ext)
            if data_url:
                unplaced.append({
                    'name': f.rsplit('/', 1)[-1], 'dataUrl': data_url,
                })

    return {
        'sheetImages': {str(k): v for k, v in sheet_images.items()},
        'unplaced': unplaced,
    }


@router.get(
    "/{todo_id}/progress/{log_id}/attachments/{attachment_id}/excel-images",
    summary="提取 Excel 内嵌图片",
    description="从 xlsx 文件中提取内嵌图片，EMF/WMF 自动转为 PNG。",
    responses={404: {"model": APIResponse}},
)
async def get_excel_images(
    todo_id: int,
    log_id: int,
    attachment_id: int,
    db: DbDep,
) -> dict:
    """提取 xlsx 内嵌图片，返回 base64 dataUrl 列表。"""
    att = await crud.get_attachment(db, attachment_id)
    if att is None or att.log_id != log_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="附件不存在"
        )
    file_path = Path(att.file_path)
    if not file_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="附件文件已丢失"
        )
    try:
        result = await asyncio.to_thread(_extract_excel_images, str(file_path))
        return result
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"图片提取失败：{e}",
        ) from e


# ===== 周报路由（独立前缀）=====

weekly_router = APIRouter(prefix="/api/v1", tags=["周报"])


@weekly_router.get(
    "/weekly-report",
    response_model=WeeklyReportResponse,
    summary="获取本周工作报告",
    description="返回本周进行中和已完成的任务数据，用于展示和生成周报。",
)
async def get_weekly_report(db: DbDep) -> WeeklyReportResponse:
    """获取本周报告数据。"""
    data = await crud.get_weekly_report_data(db)
    return WeeklyReportResponse(**data)


@weekly_router.post(
    "/weekly-summary",
    response_model=WeeklySummaryResponse,
    summary="AI 生成周工作总结",
    description="调用 DeepSeek API，基于周报数据生成专业的工作总结。",
)
async def generate_weekly_summary(body: WeeklySummaryRequest) -> WeeklySummaryResponse:
    """调用 DeepSeek API 生成周报总结。"""
    if not settings.deepseek_api_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="DeepSeek API Key 未配置",
        )

    # 用户自定义提示词优先，否则使用默认提示词
    default_prompt = """以下是本周的工作任务情况，请帮我生成一份专业的周工作总结报告。

要求：
1. 语言简洁专业，使用中文
2. 分"已完成工作"和"进行中工作"两个部分
3. 对每项工作的完成情况做简要概括
4. 最后给出本周工作总体评价和下周建议"""

    user_instruction = body.custom_prompt.strip() if body.custom_prompt else default_prompt
    prompt = f"""{user_instruction}

工作数据如下：
{body.report_text}"""

    payload = {
        "model": "deepseek-chat",
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.7,
        "max_tokens": 2000,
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
            return WeeklySummaryResponse(summary=summary)
    except httpx.HTTPStatusError as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"AI 服务调用失败：{e}",
        ) from e
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"AI 服务调用失败：{e}",
        ) from e
