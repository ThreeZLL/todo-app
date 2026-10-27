"""报销事项、原件、逐页数据、审核快照及审计事件。"""
from datetime import datetime
from decimal import Decimal
from sqlalchemy import BigInteger, Integer, String, DateTime, JSON, LargeBinary, Boolean, ForeignKey, Numeric, func
from sqlalchemy.dialects.mysql import LONGBLOB
from sqlalchemy.orm import Mapped, mapped_column
from backend.core.database import Base

ID = BigInteger().with_variant(Integer, 'sqlite')


class ReceptionClaim(Base):
    __tablename__ = 'reception_claims'
    id: Mapped[int] = mapped_column(ID, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey('users.id'), index=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    status: Mapped[str] = mapped_column(String(30), default='pending', index=True)
    info: Mapped[dict] = mapped_column(JSON)
    info_origins: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    confirmed_version: Mapped[int | None] = mapped_column(Integer, nullable=True)
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now(), index=True)


class ReceptionFile(Base):
    __tablename__ = 'reception_files'
    id: Mapped[int] = mapped_column(ID, primary_key=True, autoincrement=True)
    claim_id: Mapped[int] = mapped_column(ID, ForeignKey('reception_claims.id'), index=True)
    filename: Mapped[str] = mapped_column(String(255))
    mime: Mapped[str] = mapped_column(String(50))
    digest: Mapped[str] = mapped_column(String(64), index=True)
    source: Mapped[bytes] = mapped_column(LargeBinary().with_variant(LONGBLOB(), 'mysql'), deferred=True)


class ReceptionPage(Base):
    __tablename__ = 'reception_pages'
    id: Mapped[int] = mapped_column(ID, primary_key=True, autoincrement=True)
    claim_id: Mapped[int] = mapped_column(ID, ForeignKey('reception_claims.id'), index=True)
    file_id: Mapped[int] = mapped_column(ID, ForeignKey('reception_files.id'), index=True)
    page_number: Mapped[int] = mapped_column(Integer)
    kind: Mapped[str] = mapped_column(String(20))
    group: Mapped[str] = mapped_column(String(80), default='1')
    data: Mapped[dict] = mapped_column(JSON)
    original: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    reviewed: Mapped[bool] = mapped_column(Boolean, default=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    recognition_error: Mapped[str | None] = mapped_column(String(500), nullable=True)


class ReceptionAudit(Base):
    __tablename__ = 'reception_audits'
    id: Mapped[int] = mapped_column(ID, primary_key=True, autoincrement=True)
    claim_id: Mapped[int] = mapped_column(ID, ForeignKey('reception_claims.id'), index=True)
    version: Mapped[int] = mapped_column(Integer)
    scope: Mapped[str] = mapped_column(String(20), default='overall', server_default='overall', index=True)
    rule_version: Mapped[str] = mapped_column(String(80))
    snapshot: Mapped[dict] = mapped_column(JSON)
    findings: Mapped[list] = mapped_column(JSON)
    decisions: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class ReceptionEvent(Base):
    __tablename__ = 'reception_events'
    id: Mapped[int] = mapped_column(ID, primary_key=True, autoincrement=True)
    claim_id: Mapped[int] = mapped_column(ID, ForeignKey('reception_claims.id'), index=True)
    actor_id: Mapped[int] = mapped_column(BigInteger, ForeignKey('users.id'))
    action: Mapped[str] = mapped_column(String(50))
    detail: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class ReceptionAIJob(Base):
    """持久化复审任务；通过条件更新认领，网络等待不持有数据库事务。"""
    __tablename__ = 'reception_ai_jobs'
    id: Mapped[int] = mapped_column(ID, primary_key=True, autoincrement=True)
    claim_id: Mapped[int] = mapped_column(ID, ForeignKey('reception_claims.id'), index=True)
    actor_id: Mapped[int] = mapped_column(BigInteger, ForeignKey('users.id'))
    input_digest: Mapped[str] = mapped_column(String(64), index=True)
    status: Mapped[str] = mapped_column(String(20), default='queued', index=True)
    payload: Mapped[dict] = mapped_column(JSON)
    result: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    error_code: Mapped[str | None] = mapped_column(String(80), nullable=True)
    audit_id: Mapped[int | None] = mapped_column(ID, ForeignKey('reception_audits.id'), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class ReceptionWine(Base):
    """酒水库：品种、规格、容量与售价，是领料单限价和价格判断的唯一依据。"""
    __tablename__ = 'reception_wines'
    id: Mapped[int] = mapped_column(ID, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(200), index=True)
    specification: Mapped[str] = mapped_column(String(100), default='')
    kind: Mapped[str] = mapped_column(String(20), default='other')
    bottle_ml: Mapped[Decimal | None] = mapped_column(Numeric(10, 3), nullable=True)
    bottle_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    notes: Mapped[str] = mapped_column(String(1000), default='')
    version: Mapped[int] = mapped_column(Integer, default=1)
    updated_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())
