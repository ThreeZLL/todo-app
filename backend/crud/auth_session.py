"""Refresh-token session persistence and revocation helpers."""
from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


def hash_refresh_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def new_session_id() -> str:
    return str(uuid4())


async def create_session(
    db: AsyncSession,
    *,
    session_id: str,
    family_id: str,
    user_id: int,
    token: str,
    expires_at: datetime,
    ip_address: str | None,
    user_agent: str | None,
) -> None:
    await db.execute(
        text(
            "INSERT INTO auth_sessions "
            "(id, family_id, user_id, token_hash, expires_at, ip_address, user_agent) "
            "VALUES (:id, :family_id, :user_id, :token_hash, :expires_at, :ip_address, :user_agent)"
        ),
        {
            "id": session_id,
            "family_id": family_id,
            "user_id": user_id,
            "token_hash": hash_refresh_token(token),
            "expires_at": expires_at.replace(tzinfo=None),
            "ip_address": ip_address,
            "user_agent": (user_agent or "")[:512],
        },
    )


async def get_for_update(db: AsyncSession, session_id: str):
    result = await db.execute(
        text("SELECT * FROM auth_sessions WHERE id = :id FOR UPDATE"),
        {"id": session_id},
    )
    return result.mappings().first()


async def revoke_session(db: AsyncSession, session_id: str, rotated_to_id: str | None = None) -> None:
    await db.execute(
        text(
            "UPDATE auth_sessions SET revoked_at = COALESCE(revoked_at, UTC_TIMESTAMP()), "
            "rotated_to_id = COALESCE(:rotated_to_id, rotated_to_id), "
            "last_used_at = UTC_TIMESTAMP() WHERE id = :id"
        ),
        {"id": session_id, "rotated_to_id": rotated_to_id},
    )


async def revoke_family(db: AsyncSession, family_id: str) -> None:
    await db.execute(
        text("UPDATE auth_sessions SET revoked_at = COALESCE(revoked_at, UTC_TIMESTAMP()) WHERE family_id = :family_id"),
        {"family_id": family_id},
    )


async def revoke_user_sessions(db: AsyncSession, user_id: int) -> None:
    await db.execute(
        text("UPDATE auth_sessions SET revoked_at = COALESCE(revoked_at, UTC_TIMESTAMP()) WHERE user_id = :user_id"),
        {"user_id": user_id},
    )