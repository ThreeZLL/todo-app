"""Contracts for scoped native attachment opening."""
from pydantic import BaseModel, Field


class NativeOpenRequest(BaseModel):
    todo_id: int = Field(gt=0)
    log_id: int = Field(gt=0)
    attachment_id: int = Field(gt=0)


class NativeOpenTicket(BaseModel):
    ticket: str
    file_name: str
    extension: str
    expires_in: int = 120


class NativeOpenClaims(NativeOpenRequest):
    user_id: int = Field(gt=0)
    exp: int
    purpose: str
