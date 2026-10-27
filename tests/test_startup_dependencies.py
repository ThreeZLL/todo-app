"""Smoke checks for dependencies required by startup and login on Windows."""

from zoneinfo import ZoneInfo

from backend.core.security import hash_password, verify_password


def test_shanghai_timezone_is_available():
    assert ZoneInfo("Asia/Shanghai").key == "Asia/Shanghai"


def test_password_backend_roundtrip():
    password = "startup-smoke-test"
    hashed = hash_password(password)
    assert verify_password(password, hashed)
    assert not verify_password("wrong-password", hashed)
