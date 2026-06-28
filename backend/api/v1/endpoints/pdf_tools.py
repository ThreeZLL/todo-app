"""PDF 工具 API 路由，提供文件转 PDF 功能。"""

import asyncio
import os
import shutil
import tempfile
from pathlib import Path
from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, BackgroundTasks, Depends, Form, HTTPException, UploadFile, status
from fastapi.responses import FileResponse

from backend.core.config import settings
from backend.core.deps import get_current_user
from backend.services.pdf_converter import SUPPORTED_EXTENSIONS, PDF_TO_WORD_EXTENSIONS, convert_to_pdf, convert_pdf_to_word

router = APIRouter(
    prefix="/api/v1/pdf",
    tags=["PDF工具"],
    dependencies=[Depends(get_current_user)],
)


def _cleanup_temp_dir(pdf_path: str) -> None:
    """删除临时 PDF 文件及其所在临时目录。

    Args:
        pdf_path: PDF 文件路径。
    """
    try:
        parent = os.path.dirname(pdf_path)
        if parent and os.path.isdir(parent) and "pdf_convert_" in parent:
            shutil.rmtree(parent, ignore_errors=True)
    except Exception:
        pass


@router.post(
    "/convert",
    summary="转换文件为 PDF",
    description="上传 Word/Excel/PDF 文件，转换为 PDF，可选加密或禁止复制。",
    responses={
        400: {"description": "不支持的文件类型或参数错误"},
        500: {"description": "转换失败"},
    },
)
async def convert_pdf(
    background_tasks: BackgroundTasks,
    file: UploadFile,
    encrypt: Annotated[bool, Form(description="是否加密（需密码打开）")] = False,
    disallow_copy: Annotated[bool, Form(description="是否禁止复制内容")] = False,
    password: Annotated[str, Form(description="加密密码")] = "",
) -> FileResponse:
    """将上传的文件转换为 PDF，返回 PDF 文件下载。

    支持 Word(.doc/.docx)、Excel(.xls/.xlsx)、PDF 格式。
    加密和禁止复制可独立或组合使用。
    """
    if not file.filename:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="文件名不能为空")

    safe_filename = Path(file.filename).name
    suffix = Path(safe_filename).suffix.lower()
    if suffix not in SUPPORTED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"不支持的文件类型：{suffix}，仅支持 {', '.join(sorted(SUPPORTED_EXTENSIONS))}",
        )

    if encrypt and not password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="选择加密时必须设置密码",
        )

    # 保存上传文件到临时目录
    upload_tmpdir = tempfile.mkdtemp(prefix="pdf_upload_")
    upload_path = os.path.join(upload_tmpdir, safe_filename)
    try:
        content = await file.read()
        max_bytes = settings.max_upload_size_mb * 1024 * 1024
        if len(content) > max_bytes:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=f"文件大小超过限制（最大 {settings.max_upload_size_mb} MB）",
            )
        with open(upload_path, "wb") as f:
            f.write(content)
    except Exception as e:
        shutil.rmtree(upload_tmpdir, ignore_errors=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"文件保存失败：{e}",
        ) from e

    # 转换（CPU 密集型，放到线程池）
    try:
        pdf_path = await asyncio.to_thread(
            convert_to_pdf,
            upload_path,
            safe_filename,
            encrypt,
            disallow_copy,
            password or None,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) from e
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"转换失败：{e}",
        ) from e
    finally:
        shutil.rmtree(upload_tmpdir, ignore_errors=True)

    # 生成下载文件名
    base_name = Path(safe_filename).stem
    download_name = f"{base_name}.pdf"

    # 后台任务清理 PDF 临时文件
    background_tasks.add_task(_cleanup_temp_dir, pdf_path)

    # RFC 5987 编码，支持中文文件名
    encoded_name = quote(download_name, safe="")
    safe_ascii = download_name.encode("ascii", errors="replace").decode("ascii")

    return FileResponse(
        path=pdf_path,
        media_type="application/pdf",
        filename=download_name,
        headers={
            "Content-Disposition": (
                f'attachment; filename="{safe_ascii}"; filename*=UTF-8\'\'{encoded_name}'
            )
        },
    )


def _cleanup_pdf2word_dir(docx_path: str) -> None:
    """删除 PDF 转 Word 的临时目录。

    Args:
        docx_path: 生成的 Word 文件路径。
    """
    try:
        parent = os.path.dirname(docx_path)
        if parent and os.path.isdir(parent) and "pdf2word_" in parent:
            shutil.rmtree(parent, ignore_errors=True)
    except Exception:
        pass


@router.post(
    "/to-word",
    summary="PDF 转 Word",
    description="上传 PDF 文件，转换为 Word (.docx) 文档。",
    responses={
        400: {"description": "不支持的文件类型或参数错误"},
        500: {"description": "转换失败"},
    },
)
async def pdf_to_word(
    background_tasks: BackgroundTasks,
    file: UploadFile,
) -> FileResponse:
    """将上传的 PDF 文件转换为 Word (.docx) 文档。

    仅支持 .pdf 格式。
    """
    if not file.filename:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="文件名不能为空")

    safe_filename = Path(file.filename).name
    suffix = Path(safe_filename).suffix.lower()
    if suffix not in PDF_TO_WORD_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"不支持的文件类型：{suffix}，仅支持 PDF 文件",
        )

    # 保存上传文件到临时目录
    upload_tmpdir = tempfile.mkdtemp(prefix="pdf2word_upload_")
    upload_path = os.path.join(upload_tmpdir, safe_filename)
    try:
        content = await file.read()
        max_bytes = settings.max_upload_size_mb * 1024 * 1024
        if len(content) > max_bytes:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=f"文件大小超过限制（最大 {settings.max_upload_size_mb} MB）",
            )
        with open(upload_path, "wb") as f:
            f.write(content)
    except Exception as e:
        shutil.rmtree(upload_tmpdir, ignore_errors=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"文件保存失败：{e}",
        ) from e

    # 转换（CPU 密集型，放到线程池）
    try:
        docx_path = await asyncio.to_thread(
            convert_pdf_to_word,
            upload_path,
            safe_filename,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) from e
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"转换失败：{e}",
        ) from e
    finally:
        shutil.rmtree(upload_tmpdir, ignore_errors=True)

    # 生成下载文件名
    base_name = Path(safe_filename).stem
    download_name = f"{base_name}.docx"

    # 后台任务清理临时文件
    background_tasks.add_task(_cleanup_pdf2word_dir, docx_path)

    # RFC 5987 编码，支持中文文件名
    encoded_name = quote(download_name, safe="")
    safe_ascii = download_name.encode("ascii", errors="replace").decode("ascii")

    return FileResponse(
        path=docx_path,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        filename=download_name,
        headers={
            "Content-Disposition": (
                f'attachment; filename="{safe_ascii}"; filename*=UTF-8\'\'{encoded_name}'
            )
        },
    )
