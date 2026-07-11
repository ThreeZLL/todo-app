from backend.core.security import create_refresh_token, decode_token
from backend.schemas.auth import ChangePasswordRequest, UserCreate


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