"""Additive, idempotent question database initialization; never replaces edits."""
import json
from pathlib import Path

from sqlalchemy import select

from backend.core.database import engine
from backend.models.question_bank import QuestionAccount, QuestionCatalog, QuestionReceipt
from backend.schemas.question_bank import questions


async def ensure_question_schema() -> None:
    async with engine.begin() as conn:
        for table in (QuestionAccount.__table__, QuestionReceipt.__table__, QuestionCatalog.__table__):
            await conn.run_sync(lambda sync, table=table: table.create(sync, checkfirst=True))
        names = ['', '二', '三', '四', '五', '六', '七', '八', '九', '十']
        for index, suffix in enumerate(names, 1):
            bank_id = 'cdga' if index == 1 else f'cdga-{index}'
            exists = await conn.execute(select(QuestionCatalog.id).where(QuestionCatalog.id == bank_id))
            if exists.first():
                continue
            file = Path(__file__).resolve().parents[1] / 'data' / 'questions' / ('cdga-questions.json' if index == 1 else f'cdga-questions-{index}.json')
            data = json.loads(file.read_text(encoding='utf-8'))
            questions(data)
            await conn.execute(QuestionCatalog.__table__.insert().values(id=bank_id, name='CDGA 模拟题' + (f'（{suffix}）' if suffix else ''), position=index, questions=data))
