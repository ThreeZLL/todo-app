import pytest
from pydantic import ValidationError

from backend.schemas.memo import MemoCreate, MemoUpdate


def test_memo_content_is_trimmed_and_required() -> None:
    memo = MemoCreate.model_validate({"content": "  记录临时事项  "})
    assert memo.content == "记录临时事项"
    with pytest.raises(ValidationError):
        MemoCreate.model_validate({"content": "   "})


def test_memo_update_rejects_blank_content() -> None:
    with pytest.raises(ValidationError):
        MemoUpdate.model_validate({"content": ""})
