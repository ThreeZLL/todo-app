"""PDF 转换服务：Word/Excel/PDF 转 PDF，支持加密和禁止复制。

依赖：
- pywin32（Word/Excel COM 自动化，需要 Windows + Microsoft Office 或 WPS）
- pypdf（PDF 加密与权限控制）
"""

import os
import secrets
import shutil
import tempfile
from pathlib import Path

from pypdf import PdfReader, PdfWriter
from pypdf.constants import UserAccessPermissions

# 支持的源文件扩展名
SUPPORTED_EXTENSIONS = {".doc", ".docx", ".xls", ".xlsx", ".pdf"}

# PDF 转 Word 支持的源扩展名
PDF_TO_WORD_EXTENSIONS = {".pdf"}


def _office_prog_id(office: str, wps: str) -> str:
    """Use WPS's native COM registration when installed.

    WPS can register Microsoft's ProgIDs without a working activation endpoint;
    activating the native ProgID avoids that compatibility alias hanging.
    """
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, wps + r"\CLSID"):
            return wps
    except FileNotFoundError:
        return office


def _word_to_pdf(file_path: str, pdf_path: str) -> None:
    """通过 Word COM 将 Word 文档导出为 PDF。

    Args:
        file_path: 源 Word 文件绝对路径。
        pdf_path: 输出 PDF 文件绝对路径。

    Raises:
        RuntimeError: Word COM 转换失败。
    """
    import pythoncom
    import win32com.client

    pythoncom.CoInitialize()
    word = None
    doc = None
    try:
        word = win32com.client.DispatchEx(_office_prog_id("Word.Application", "KWPS.Application"))
        word.Visible = False
        doc = word.Documents.Open(os.path.abspath(file_path))
        doc.ExportAsFixedFormat(
            OutputFileName=os.path.abspath(pdf_path),
            ExportFormat=17,        # wdExportFormatPDF
            OpenAfterExport=False,
            OptimizeFor=0,          # wdExportOptimizeForPrint
            CreateBookmarks=1,      # wdExportCreateHeadingBookmarks
        )
    finally:
        if doc:
            doc.Close(False)
        if word:
            word.Quit()
        pythoncom.CoUninitialize()


def _excel_to_pdf(file_path: str, pdf_path: str) -> None:
    """通过 Excel COM 将工作簿导出为 PDF。

    Args:
        file_path: 源 Excel 文件绝对路径。
        pdf_path: 输出 PDF 文件绝对路径。

    Raises:
        RuntimeError: Excel COM 转换失败。
    """
    import pythoncom
    import win32com.client

    pythoncom.CoInitialize()
    excel = None
    wb = None
    try:
        excel = win32com.client.DispatchEx(_office_prog_id("Excel.Application", "KET.Application"))
        excel.Visible = False
        excel.DisplayAlerts = False
        wb = excel.Workbooks.Open(os.path.abspath(file_path))
        wb.ExportAsFixedFormat(
            Type=0,                 # xlTypePDF
            Filename=os.path.abspath(pdf_path),
            Quality=0,              # xlQualityStandard
            IncludeDocProperties=True,
            IgnorePrintAreas=False,
            OpenAfterPublish=False,
        )
    finally:
        if wb:
            wb.Close(False)
        if excel:
            excel.Quit()
        pythoncom.CoUninitialize()


def _protect_pdf(
    input_pdf: str,
    output_pdf: str,
    encrypt: bool,
    disallow_copy: bool,
    password: str | None,
) -> None:
    """对 PDF 进行加密或禁止复制处理。

    Args:
        input_pdf: 原始 PDF 路径。
        output_pdf: 加密后输出 PDF 路径。
        encrypt: 是否加密（需密码才能打开）。
        disallow_copy: 是否禁止复制/提取文本。
        password: 加密密码（encrypt=True 时使用）。
    """
    reader = PdfReader(input_pdf)
    writer = PdfWriter()

    for page in reader.pages:
        writer.add_page(page)

    user_pwd = password if (encrypt and password) else ""
    owner_pwd = secrets.token_hex(16)

    if disallow_copy:
        # 允许打印、修改、批注、填表、组装，但禁止复制/提取文本（不含 EXTRACT）
        permissions = (
            UserAccessPermissions.R2
            | UserAccessPermissions.PRINT
            | UserAccessPermissions.MODIFY
            | UserAccessPermissions.ADD_OR_MODIFY
            | UserAccessPermissions.FILL_FORM_FIELDS
            | UserAccessPermissions.ASSEMBLE_DOC
            | UserAccessPermissions.PRINT_TO_REPRESENTATION
        )
        writer.encrypt(
            user_password=user_pwd,
            owner_password=owner_pwd,
            permissions_flag=permissions,
            algorithm="AES-256",
        )
    else:
        # 全部权限（仅加密打开，不限制操作）
        writer.encrypt(
            user_password=user_pwd,
            owner_password=owner_pwd,
            algorithm="AES-256",
        )

    with open(output_pdf, "wb") as f:
        writer.write(f)


def _pdf_to_word(file_path: str, docx_path: str) -> None:
    """使用 pdf2docx 库将 PDF 转换为 Word 文档（无需安装 Word/WPS）。

    Args:
        file_path: 源 PDF 文件绝对路径。
        docx_path: 输出 Word 文件绝对路径。

    Raises:
        RuntimeError: 转换失败。
    """
    from pdf2docx import Converter

    try:
        cv = Converter(file_path)
        cv.convert(docx_path)
        cv.close()
    except Exception as e:
        raise RuntimeError(f"PDF 转 Word 失败：{e}") from e


def convert_pdf_to_word(file_path: str, file_name: str) -> str:
    """将 PDF 文件转换为 Word (.docx) 文档。

    Args:
        file_path: 源 PDF 文件绝对路径。
        file_name: 原始文件名（用于判断类型）。

    Returns:
        生成的 Word 文件绝对路径。

    Raises:
        ValueError: 文件类型不支持。
        RuntimeError: COM 转换失败。
    """
    suffix = Path(file_name).suffix.lower()
    if suffix not in PDF_TO_WORD_EXTENSIONS:
        raise ValueError(
            f"不支持的文件类型：{suffix}，仅支持 PDF 文件"
        )

    tmpdir = tempfile.mkdtemp(prefix="pdf2word_")
    docx_path = os.path.join(tmpdir, Path(file_name).stem + ".docx")

    _pdf_to_word(file_path, docx_path)

    return docx_path


def convert_to_pdf(
    file_path: str,
    file_name: str,
    encrypt: bool = False,
    disallow_copy: bool = False,
    password: str | None = None,
) -> str:
    """将 Word/Excel/PDF 文件转换为 PDF，可选拓加密或禁止复制。

    Args:
        file_path: 源文件绝对路径。
        file_name: 原始文件名（用于判断类型）。
        encrypt: 是否加密 PDF（需要密码才能打开）。
        disallow_copy: 是否禁止复制 PDF 内容。
        password: 加密密码（encrypt=True 时使用）。

    Returns:
        生成的 PDF 文件绝对路径。

    Raises:
        ValueError: 文件类型不支持。
        RuntimeError: COM 转换失败。
    """
    suffix = Path(file_name).suffix.lower()
    if suffix not in SUPPORTED_EXTENSIONS:
        raise ValueError(
            f"不支持的文件类型：{suffix}，仅支持 {', '.join(sorted(SUPPORTED_EXTENSIONS))}"
        )

    tmpdir = tempfile.mkdtemp(prefix="pdf_convert_")
    raw_pdf = os.path.join(tmpdir, "raw.pdf")
    final_pdf = os.path.join(tmpdir, "output.pdf")

    # 第一步：转换为 PDF
    if suffix == ".pdf":
        shutil.copy2(file_path, raw_pdf)
    elif suffix in (".doc", ".docx"):
        _word_to_pdf(file_path, raw_pdf)
    else:  # .xls, .xlsx
        _excel_to_pdf(file_path, raw_pdf)

    # 第二步：加密/禁止复制
    if encrypt or disallow_copy:
        _protect_pdf(raw_pdf, final_pdf, encrypt, disallow_copy, password)
    else:
        shutil.copy2(raw_pdf, final_pdf)

    return final_pdf
