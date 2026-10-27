"""Validated, allowlisted learning-document transport."""
import json
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

KEY = re.compile(r"^(question-bank-library:v1|wrong-question-bank:v1|question-bank-edits:v1|question-import-prompt:v1|question-issues:v1|question-bank:(cdga(?:-\d+)?|custom-[a-zA-Z0-9-]+|wrong-book|important-book|mixed-practice):v1)$")


class Question(BaseModel):
    id: int = Field(gt=0)
    title: str = Field(min_length=1, max_length=50000)
    options: list[dict] = Field(min_length=4, max_length=4)
    answer: Literal['A', 'B', 'C', 'D']
    explanation: str = Field(max_length=100000)

    @field_validator('options')
    @classmethod
    def valid_options(cls, options: list[dict]) -> list[dict]:
        if {o.get('key') for o in options} != set('ABCD') or any(not isinstance(o.get('text'), str) or not o['text'].strip() for o in options):
            raise ValueError('Invalid question options')
        return options


def questions(value: object) -> None:
    if not isinstance(value, list) or not value or len(value) > 20000:
        raise ValueError('Invalid question list')
    parsed = [Question.model_validate(q) for q in value]
    if len({q.id for q in parsed}) != len(parsed):
        raise ValueError('Duplicate question numbers')


def counter(value: object) -> bool:
    return type(value) is int and 0 <= value <= 9007199254740991


def validate_records(records: dict[str, str]) -> dict[str, str]:
    if len(records) > 2000 or len(json.dumps(records, ensure_ascii=False).encode()) > 20_000_000:
        raise ValueError('Learning data exceeds limit')
    for key, raw in records.items():
        if not KEY.fullmatch(key):
            raise ValueError('Unsupported learning data key')
        value = json.loads(raw)
        if key == 'question-bank-library:v1':
            if not isinstance(value, list) or any(not isinstance(b, dict) or not re.fullmatch(r'custom-[a-zA-Z0-9-]+', str(b.get('id', ''))) or not isinstance(b.get('name'), str) or not b['name'].strip() or not isinstance(b.get('source'), str) or not b['source'].strip() for b in value):
                raise ValueError('Invalid custom library')
            if len({b['id'] for b in value}) != len(value):
                raise ValueError('Duplicate bank identity')
            continue
        if not isinstance(value, dict) or value.get('version') != 1:
            raise ValueError('Invalid learning data version')
        if key == 'wrong-question-bank:v1':
            if not isinstance(value.get('items'), list) or not isinstance(value.get('migratedBanks'), list) or not isinstance(value.get('attempts', {}), dict):
                raise ValueError('Invalid wrong question ledger')
            for item in value['items']:
                questions([item.get('question')])
                if json.loads(item['key']) != [item['bankId'], item['question']['id']]:
                    raise ValueError('Invalid question identity')
            counts = [*value.get('attempts', {}).values(), *value['items']]
            if any(not counter(c.get('wrongCount', 0)) or not counter(c.get('correctCount', 0)) for c in counts):
                raise ValueError('Invalid answer count')
        elif key == 'question-bank-edits:v1':
            if not isinstance(value.get('banks'), dict):
                raise ValueError('Invalid revisions')
            for revision in value['banks'].values():
                questions(revision['questions'])
                if revision.get('previous') is not None:
                    questions(revision['previous'])
                if not counter(revision.get('nextId')):
                    raise ValueError('Invalid next question number')
        elif key == 'question-import-prompt:v1':
            if not isinstance(value.get('text'), str) or not value['text'].strip() or len(value['text']) > 20000:
                raise ValueError('Invalid import prompt')
        elif key.startswith('question-bank:'):
            if not isinstance(value.get('answers'), dict) or any(not re.fullmatch(r'[1-9]\d*', k) or v not in 'ABCD' or len(v) != 1 for k, v in value['answers'].items()):
                raise ValueError('Invalid answers')
            if not counter(value.get('questionId')) or value['questionId'] == 0:
                raise ValueError('Invalid position')
            if 'sessionQuestions' in value:
                questions(value['sessionQuestions'])
            for r in value.get('history', []):
                if not all(counter(r.get(k)) for k in ('total', 'answered', 'correct')) or not 0 <= r['correct'] <= r['answered'] <= r['total']:
                    raise ValueError('Invalid learning round')
    return records


class DocumentWrite(BaseModel):
    model_config = ConfigDict(extra='forbid')
    account_id: int = Field(gt=0)
    revision: int = Field(ge=0)
    operation_id: str = Field(pattern=r'^[a-zA-Z0-9-]{16,80}$')
    records: dict[str, str]

    @field_validator('records')
    @classmethod
    def validate_data(cls, value: dict[str, str]) -> dict[str, str]:
        try:
            return validate_records(value)
        except (KeyError, TypeError, AttributeError) as exc:
            raise ValueError('Invalid learning document') from exc


class DocumentMigration(DocumentWrite):
    local_backups: str | None = Field(default=None, max_length=50_000_000)


class DocumentResponse(BaseModel):
    account_id: int
    revision: int
    records: dict[str, str]


class CatalogResponse(BaseModel):
    id: str
    name: str
    questions: list[dict]
