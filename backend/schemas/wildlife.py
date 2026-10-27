"""可维护的菜单野生动物线索词库；匹配只产生待核实结论。"""
from typing import Annotated, Literal
import unicodedata
from pydantic import BaseModel, Field, StringConstraints, field_validator

Term = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]


class WildlifeWrite(BaseModel):
    name: Term
    category: Literal['protected', 'prohibited', 'conditional', 'domestic', 'exclusion']
    aliases: list[Term] = Field(default_factory=list, max_length=120)
    keywords: list[Term] = Field(min_length=1, max_length=80)
    exclusions: list[Term] = Field(default_factory=list, max_length=40)
    condition: str = Field(default='', max_length=1000)
    source: str = Field(min_length=1, max_length=1000)
    source_url: str = Field(default='', max_length=2000)
    enabled: bool = True

    @field_validator('aliases', 'keywords', 'exclusions')
    @classmethod
    def meaningful_terms(cls, values: list[str]) -> list[str]:
        if any(not any(unicodedata.category(c)[0] in ('L', 'N') for c in word) for word in values):
            raise ValueError('词语不能只包含空格或标点')
        return list(dict.fromkeys(values))

    @field_validator('source')
    @classmethod
    def nonempty_source(cls, value: str) -> str:
        if not value.strip():
            raise ValueError('请填写依据来源')
        return value.strip()

    @field_validator('source_url')
    @classmethod
    def safe_url(cls, value: str) -> str:
        if value and not value.startswith(('https://', 'http://')):
            raise ValueError('依据链接只支持 http 或 https')
        return value


class WildlifeEdit(WildlifeWrite):
    version: int = Field(ge=0)


class WildlifeEntry(WildlifeWrite):
    id: str
    version: int = 0
    updated_at: str


class SimpleWildlifeWrite(BaseModel):
    library: Literal['risk', 'exclusion']
    name: Term
    aliases: list[Term] = Field(default_factory=list, max_length=120)
    enabled: bool = True

    _terms = field_validator('aliases')(WildlifeWrite.meaningful_terms.__func__)


class SimpleWildlifeEdit(SimpleWildlifeWrite):
    version: int = Field(ge=0)


class SimpleWildlifeEntry(SimpleWildlifeEdit):
    id: str
