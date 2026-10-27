"""Regression checks for PDF conversion dependencies and error diagnostics."""

import asyncio
import io
import sys
from unittest.mock import MagicMock, Mock

import pytest
from fastapi import BackgroundTasks, HTTPException, UploadFile
from pypdf import PdfWriter

from backend.api.v1.endpoints import pdf_tools
from backend.services.pdf_converter import _office_prog_id


@pytest.mark.skipif(sys.platform != "win32", reason="Windows COM registration")
@pytest.mark.parametrize("installed", [True, False])
@pytest.mark.parametrize("office,wps", [
    ("Word.Application", "KWPS.Application"),
    ("Excel.Application", "KET.Application"),
])
def test_office_selection_avoids_wps_compatibility_alias(monkeypatch, installed, office, wps) -> None:
    import winreg

    registry = MagicMock()
    if not installed:
        registry.side_effect = FileNotFoundError
    monkeypatch.setattr(winreg, "OpenKey", registry)

    assert _office_prog_id(office, wps) == (wps if installed else office)
    registry.assert_called_once_with(winreg.HKEY_CLASSES_ROOT, wps + r"\CLSID")


@pytest.mark.skipif(sys.platform != "win32", reason="Office automation requires Windows")
def test_windows_office_dependencies_are_installed() -> None:
    # A fresh install of requirements.txt must support the Office conversion path.
    import pythoncom
    import win32com.client

    assert callable(pythoncom.CoInitialize)
    assert callable(win32com.client.DispatchEx)


def test_conversion_failure_is_logged_without_exposing_details(monkeypatch, caplog) -> None:
    source = io.BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    writer.write(source)
    source.seek(0)
    monkeypatch.setattr(
        pdf_tools, "convert_to_pdf", Mock(side_effect=RuntimeError("conversion diagnostic"))
    )
    upload = UploadFile(filename="sample.pdf", file=source)

    with pytest.raises(HTTPException) as caught:
        asyncio.run(pdf_tools.convert_pdf(BackgroundTasks(), upload))

    assert caught.value.status_code == 500
    assert caught.value.detail == "内部处理失败"
    assert "PDF conversion failed (source_type=.pdf)" in caplog.text
    assert "conversion diagnostic" in caplog.text
