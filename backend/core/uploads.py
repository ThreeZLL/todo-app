"""Upload validation helpers shared by API endpoints."""

from pathlib import Path

from fastapi import HTTPException, UploadFile, status

from backend.core.config import settings

PROJECT_ROOT = Path(__file__).resolve().parents[2]

ALLOWED_ATTACHMENT_EXTENSIONS = {
    "pdf",
    "doc",
    "docx",
    "xls",
    "xlsx",
    "ppt",
    "pptx",
    "png",
    "jpg",
    "jpeg",
    "gif",
    "webp",
    "txt",
    "csv",
    "md",
    "markdown",
    "html",
    "htm",
    "zip",
    "rar",
    "7z",
    "tar",
    "gz",
    "tgz",
    "bz2",
}

PDF_CONVERT_EXTENSIONS = {"pdf", "doc", "docx", "xls", "xlsx"}
PDF_TO_WORD_EXTENSIONS = {"pdf"}
MAX_UPLOAD_FILES_PER_REQUEST = 10
READ_CHUNK_SIZE = 1024 * 1024

_OFFICE_ZIP_EXTENSIONS = {"docx", "xlsx", "pptx"}
_OFFICE_OLE_EXTENSIONS = {"doc", "xls", "ppt"}
_TEXT_EXTENSIONS = {"txt", "csv", "md", "markdown", "html", "htm"}

_MIME_BY_EXTENSION = {
    "pdf": {
        "application/pdf",
    },
    "doc": {
        "application/msword",
        "application/vnd.ms-word",
        "application/octet-stream",
    },
    "docx": {
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application/zip",
        "application/octet-stream",
    },
    "xls": {
        "application/vnd.ms-excel",
        "application/octet-stream",
    },
    "xlsx": {
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "application/zip",
        "application/octet-stream",
    },
    "ppt": {
        "application/vnd.ms-powerpoint",
        "application/octet-stream",
    },
    "pptx": {
        "application/vnd.openxmlformats-officedocument.presentationml.presentation",
        "application/zip",
        "application/octet-stream",
    },
    "png": {"image/png"},
    "jpg": {"image/jpeg"},
    "jpeg": {"image/jpeg"},
    "gif": {"image/gif"},
    "webp": {"image/webp"},
    "txt": {"text/plain", "application/octet-stream"},
    "csv": {"text/csv", "application/vnd.ms-excel", "text/plain", "application/octet-stream"},
    "md": {"text/markdown", "text/plain", "application/octet-stream"},
    "markdown": {"text/markdown", "text/plain", "application/octet-stream"},
    "html": {"text/html", "application/octet-stream"},
    "htm": {"text/html", "application/octet-stream"},
    "zip": {"application/zip", "application/x-zip-compressed", "application/octet-stream"},
    "rar": {"application/vnd.rar", "application/x-rar-compressed", "application/octet-stream"},
    "7z": {"application/x-7z-compressed", "application/octet-stream"},
    "tar": {"application/x-tar", "application/octet-stream"},
    "gz": {"application/gzip", "application/x-gzip", "application/octet-stream"},
    "tgz": {"application/gzip", "application/x-gzip", "application/octet-stream"},
    "bz2": {"application/x-bzip2", "application/octet-stream"},
}


def ensure_upload_path(file_path: str | Path) -> Path:
    """Resolve an attachment path and reject paths outside approved upload roots.

    Older attachments may be stored under the project-local ``uploads`` folder,
    while deployments configured with an absolute ``UPLOAD_DIR`` store new files
    elsewhere. Both locations are trusted during the migration period.
    """
    configured = Path(settings.upload_dir)
    configured_root = (configured if configured.is_absolute() else PROJECT_ROOT / configured).resolve()
    legacy_root = (PROJECT_ROOT / "uploads").resolve()
    candidate = Path(file_path).resolve()
    for root in {configured_root, legacy_root}:
        try:
            candidate.relative_to(root)
            return candidate
        except ValueError:
            continue
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Attachment not found")
def get_upload_dir(*parts: str) -> Path:
    """Return a writable upload directory under the configured upload root."""
    configured = Path(settings.upload_dir)
    upload_path = configured if configured.is_absolute() else PROJECT_ROOT / configured
    if upload_path.name in {"", ".", ".."}:
        upload_path = PROJECT_ROOT / "uploads"
    for part in parts:
        upload_path = upload_path / part
    upload_path.mkdir(parents=True, exist_ok=True)
    return upload_path

def _extension(filename: str) -> str:
    return Path(filename).suffix.lstrip(".").lower()


def _validate_mime(ext: str, content_type: str | None) -> None:
    if not content_type:
        return
    media_type = content_type.split(";", 1)[0].strip().lower()
    if media_type and media_type not in _MIME_BY_EXTENSION.get(ext, set()):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"文件 MIME 类型与扩展名不匹配：{media_type}",
        )


def _validate_magic(ext: str, data: bytes) -> None:
    head = data[:16]
    if ext == "pdf" and not head.startswith(b"%PDF"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="PDF 文件头无效")
    if ext == "png" and not head.startswith(b"\x89PNG\r\n\x1a\n"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="PNG 文件头无效")
    if ext in {"jpg", "jpeg"} and not head.startswith(b"\xff\xd8\xff"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="JPEG 文件头无效")
    if ext == "gif" and not (head.startswith(b"GIF87a") or head.startswith(b"GIF89a")):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="GIF 文件头无效")
    if ext == "webp" and not (head.startswith(b"RIFF") and data[8:12] == b"WEBP"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="WEBP 文件头无效")
    if ext in _OFFICE_ZIP_EXTENSIONS and not head.startswith(b"PK\x03\x04"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Office Open XML 文件头无效")
    if ext in _OFFICE_OLE_EXTENSIONS and not head.startswith(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Office 二进制文件头无效")
    if ext == "zip" and not head.startswith(b"PK\x03\x04"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="ZIP 文件头无效")
    if ext == "rar" and not (head.startswith(b"Rar!\x1a\x07\x00") or head.startswith(b"Rar!\x1a\x07\x01\x00")):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="RAR 文件头无效")
    if ext == "7z" and not head.startswith(b"7z\xbc\xaf\x27\x1c"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="7Z 文件头无效")
    if ext in {"gz", "tgz"} and not head.startswith(b"\x1f\x8b"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="GZIP 文件头无效")
    if ext == "bz2" and not head.startswith(b"BZh"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="BZIP2 文件头无效")
    if ext in _TEXT_EXTENSIONS and b"\x00" in data[:4096]:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="文本文件包含无效二进制内容")


async def read_validated_upload(
    file: UploadFile,
    *,
    allowed_extensions: set[str],
) -> tuple[bytes, str, str]:
    """Read an UploadFile with size, extension, MIME, and magic-byte validation."""
    if not file.filename:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="文件名不能为空")

    filename = Path(file.filename).name
    ext = _extension(filename)
    if ext not in allowed_extensions:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"不支持的文件类型：{ext}")

    _validate_mime(ext, file.content_type)

    max_bytes = settings.max_upload_size_mb * 1024 * 1024
    content = bytearray()
    while True:
        chunk = await file.read(READ_CHUNK_SIZE)
        if not chunk:
            break
        content.extend(chunk)
        if len(content) > max_bytes:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=f"文件大小超过限制（最大 {settings.max_upload_size_mb} MB）",
            )

    data = bytes(content)
    if not data:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="文件不能为空")
    _validate_magic(ext, data)
    return data, filename, ext


async def read_validated_uploads(
    files: list[UploadFile],
    *,
    allowed_extensions: set[str] = ALLOWED_ATTACHMENT_EXTENSIONS,
) -> list[tuple[bytes, str]]:
    """Validate a multi-file upload request and return file bytes with safe display names."""
    real_files = [item for item in files if item and item.filename]
    if len(real_files) > MAX_UPLOAD_FILES_PER_REQUEST:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"单次最多上传 {MAX_UPLOAD_FILES_PER_REQUEST} 个文件",
        )
    result: list[tuple[bytes, str]] = []
    for item in real_files:
        data, filename, _ext = await read_validated_upload(item, allowed_extensions=allowed_extensions)
        result.append((data, filename))
    return result
