"""AI仅返回有证据的复审建议，不接受模型指定通过状态。"""
from datetime import datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field


class StrictModel(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)


class Evidence(StrictModel):
    ref_id: str = Field(min_length=1, max_length=250)
    value: str = Field(max_length=4000)


class Concern(StrictModel):
    type: Literal['new_concern', 'existing_supplement', 'explanation_gap']
    title: str = Field(min_length=1, max_length=160)
    subject: str = Field(default='', max_length=400, description='涉及材料及项目；兼容历史响应缺省')
    rule_ids: list[str] = Field(min_length=1, max_length=8)
    related_finding_ids: list[str] = Field(default_factory=list, max_length=12)
    evidence: list[Evidence] = Field(min_length=1, max_length=16)
    reason: str = Field(min_length=1, max_length=1600)
    suggestion: str = Field(min_length=1, max_length=800)


class AIResult(StrictModel):
    summary: str = Field(min_length=1, max_length=2000)
    findings: list[Concern] = Field(max_length=60)
    limitations: list[str] = Field(max_length=30)


class StartAIReview(StrictModel):
    version: int = Field(ge=1)
    force: bool = False


class JobResponse(BaseModel):
    id: int
    claim_id: int
    status: Literal['queued', 'running', 'validating', 'completed', 'incomplete', 'failed', 'stale']
    error_code: str | None = None
    audit_id: int | None = None
    created_at: datetime
    started_at: datetime | None = None
    finished_at: datetime | None = None
