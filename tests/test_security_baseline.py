import asyncio

from fastapi import Response

from backend.api.v1.endpoints.auth import _set_refresh_cookie
from backend.core.security import create_refresh_token, decode_token
from backend.schemas.auth import ChangePasswordRequest, UserCreate
from backend.services import spreadsheet_preview
from backend.services.spreadsheet_preview import SpreadsheetPreviewTooLarge


def test_refresh_tokens_include_session_claims():
    token = create_refresh_token(7, "alice", session_id="sid", family_id="family")
    payload = decode_token(token)
    assert payload is not None
    assert payload["type"] == "refresh"
    assert payload["jti"] == "sid"
    assert payload["family_id"] == "family"


def test_password_inputs_require_twelve_characters():
    assert UserCreate.model_validate({"username": "alice", "password": "a" * 12})
    assert ChangePasswordRequest.model_validate({"old_password": "a" * 12, "new_password": "b" * 12})
    for model, value in ((UserCreate, {"username": "alice", "password": "a" * 11}), (ChangePasswordRequest, {"old_password": "a" * 11, "new_password": "b" * 12})):
        try:
            model.model_validate(value)
        except Exception:
            pass
        else:
            raise AssertionError("short password was accepted")

def test_refresh_cookie_uses_strict_same_site_policy():
    response = Response()
    _set_refresh_cookie(response, "token")
    assert "SameSite=strict" in response.headers["set-cookie"]


def test_spreadsheet_cell_budget_is_enforced(monkeypatch, tmp_path):
    monkeypatch.setattr(spreadsheet_preview, "MAX_CELLS", 2)
    csv_file = tmp_path / "sample.csv"
    csv_file.write_text("a,b,c\n", encoding="utf-8")
    result = spreadsheet_preview._parse(str(csv_file), "csv")
    assert result["truncated"] is True
    assert result["sheets"][0]["rows"] == []


def test_spreadsheet_preview_rejects_files_over_ten_mb(monkeypatch, tmp_path):
    monkeypatch.setattr(spreadsheet_preview, "MAX_FILE_SIZE", 1)
    csv_file = tmp_path / "large.csv"
    csv_file.write_bytes(b"ab")
    try:
        asyncio.run(spreadsheet_preview.preview_spreadsheet(csv_file, "csv"))
    except SpreadsheetPreviewTooLarge:
        pass
    else:
        raise AssertionError("oversized spreadsheet was accepted")

def test_spreadsheet_preview_runs_in_isolated_process(tmp_path):
    csv_file = tmp_path / "safe.csv"
    csv_file.write_text("a,b\n1,2\n", encoding="utf-8")
    result = asyncio.run(spreadsheet_preview.preview_spreadsheet(csv_file, "csv"))
    assert result["sheets"][0]["rows"] == [["a", "b"], ["1", "2"]]
