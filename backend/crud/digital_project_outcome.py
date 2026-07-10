from __future__ import annotations

import uuid
from pathlib import Path

from sqlalchemy import case, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.core.config import settings
from backend.core.uploads import get_upload_dir
from backend.models.digital_project import DigitalProjectOutcome, DigitalProjectOutcomeAttachment
from backend.schemas.digital_project_outcome import (
    DigitalProjectOutcomeCreate,
    DigitalProjectOutcomeReorderItem,
    DigitalProjectOutcomeUpdate,
)

ALLOWED_ATTACHMENT_EXTENSIONS = {
    "pdf", "doc", "docx", "xls", "xlsx", "ppt", "pptx",
    "png", "jpg", "jpeg", "gif", "webp", "txt", "csv",
}


def _ensure_upload_dir() -> Path:
    return get_upload_dir("digital-project-outcomes")


def _save_attachment_file(file_bytes: bytes, original_name: str) -> tuple[str, str, str, int]:
    suffix = Path(original_name).suffix.lstrip(".").lower()
    if suffix not in ALLOWED_ATTACHMENT_EXTENSIONS:
        raise ValueError(f"不支持的文件类型：{suffix}")

    max_bytes = settings.max_upload_size_mb * 1024 * 1024
    if len(file_bytes) > max_bytes:
        raise ValueError(f"文件大小超过限制（最大 {settings.max_upload_size_mb} MB）")

    upload_dir = _ensure_upload_dir()
    stored_name = f"{uuid.uuid4().hex}.{suffix}"
    stored_path = upload_dir / stored_name
    stored_path.write_bytes(file_bytes)
    return original_name, str(stored_path), suffix, len(file_bytes)


async def list_digital_project_outcomes(
    db: AsyncSession,
    construction_unit_id: int | None = None,
    keyword: str | None = None,
    include_deleted: bool = False,
) -> list[DigitalProjectOutcome]:
    query = select(DigitalProjectOutcome).options(
        selectinload(DigitalProjectOutcome.construction_unit),
        selectinload(DigitalProjectOutcome.attachments),
    )
    if not include_deleted:
        query = query.where(DigitalProjectOutcome.is_deleted == False)  # noqa: E712
    if construction_unit_id is not None:
        query = query.where(DigitalProjectOutcome.construction_unit_id == construction_unit_id)
    if keyword:
        like = f"%{keyword.strip()}%"
        query = query.where(
            DigitalProjectOutcome.project_name.like(like)
            | DigitalProjectOutcome.construction_outcome.like(like)
        )
    query = query.order_by(DigitalProjectOutcome.sort_order.asc(), DigitalProjectOutcome.id.asc())
    result = await db.execute(query)
    return list(result.scalars().unique().all())


async def get_digital_project_outcome(db: AsyncSession, outcome_id: int) -> DigitalProjectOutcome | None:
    result = await db.execute(
        select(DigitalProjectOutcome)
        .where(DigitalProjectOutcome.id == outcome_id)
        .options(
            selectinload(DigitalProjectOutcome.construction_unit),
            selectinload(DigitalProjectOutcome.attachments),
        )
    )
    return result.scalar_one_or_none()


async def create_digital_project_outcome(
    db: AsyncSession,
    data: DigitalProjectOutcomeCreate,
    user_id: int | None,
) -> DigitalProjectOutcome:
    item = DigitalProjectOutcome(**data.model_dump(), created_by=user_id)
    db.add(item)
    await db.flush()
    return item


async def update_digital_project_outcome(
    db: AsyncSession, item: DigitalProjectOutcome, data: DigitalProjectOutcomeUpdate
) -> DigitalProjectOutcome:
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(item, key, value)
    await db.flush()
    return item


async def soft_delete_digital_project_outcome(db: AsyncSession, item: DigitalProjectOutcome) -> None:
    item.is_deleted = True
    await db.flush()


async def reorder_digital_project_outcomes(db: AsyncSession, items: list[DigitalProjectOutcomeReorderItem]) -> None:
    if not items:
        return
    await db.execute(
        update(DigitalProjectOutcome)
        .where(DigitalProjectOutcome.id.in_([item.id for item in items]))
        .values(sort_order=case({item.id: item.sort_order for item in items}, value=DigitalProjectOutcome.id))
    )
    await db.flush()


async def add_outcome_attachment(
    db: AsyncSession,
    outcome_id: int,
    file_bytes: bytes,
    original_name: str,
) -> DigitalProjectOutcomeAttachment:
    file_name, file_path, file_type, file_size = _save_attachment_file(file_bytes, original_name)
    result = await db.execute(
        select(DigitalProjectOutcomeAttachment.sort_order)
        .where(
            DigitalProjectOutcomeAttachment.outcome_id == outcome_id,
            DigitalProjectOutcomeAttachment.is_deleted == False,  # noqa: E712
        )
        .order_by(DigitalProjectOutcomeAttachment.sort_order.desc())
        .limit(1)
    )
    max_order = result.scalar_one_or_none() or 0
    attachment = DigitalProjectOutcomeAttachment(
        outcome_id=outcome_id,
        file_name=file_name,
        file_path=file_path,
        file_type=file_type,
        file_size=file_size,
        sort_order=max_order + 1,
    )
    db.add(attachment)
    await db.flush()
    return attachment


async def get_outcome_attachment(db: AsyncSession, attachment_id: int) -> DigitalProjectOutcomeAttachment | None:
    result = await db.execute(
        select(DigitalProjectOutcomeAttachment).where(
            DigitalProjectOutcomeAttachment.id == attachment_id,
            DigitalProjectOutcomeAttachment.is_deleted == False,  # noqa: E712
        )
    )
    return result.scalar_one_or_none()


async def soft_delete_outcome_attachment(db: AsyncSession, attachment: DigitalProjectOutcomeAttachment) -> None:
    attachment.is_deleted = True
    await db.flush()
