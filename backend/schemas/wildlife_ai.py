"""模型仅判断候选与菜名的语义关系。"""
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field


class AnimalDecision(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    candidate_id: str = Field(min_length=1, max_length=160)
    verdict: Literal['ingredient', 'non_animal', 'uncertain']
    evidence: str = Field(min_length=1, max_length=200)
    reason: str = Field(min_length=1, max_length=400)


class AnimalResponse(BaseModel):
    model_config = ConfigDict(extra='forbid')
    decisions: list[AnimalDecision] = Field(min_length=1, max_length=100)
