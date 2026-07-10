"""Bounded, isolated spreadsheet preview parsing."""
from __future__ import annotations

import asyncio
import csv
import io
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

from openpyxl import load_workbook
import xlrd

MAX_SHEETS = 20
MAX_ROWS = 10_000
MAX_COLS = 200
MAX_CELLS = 100_000
PREVIEW_TIMEOUT_SECONDS = 15
_POOL = ProcessPoolExecutor(max_workers=2)


def _stringify(value: Any) -> str:
    if value is None:
        return ""
    return str(value)


def _bounded_rows(rows: Any) -> tuple[list[list[str]], bool, int, int]:
    output: list[list[str]] = []
    non_empty = 0
    truncated = False
    max_cols = 0
    for row_index, raw_row in enumerate(rows):
        if row_index >= MAX_ROWS:
            truncated = True
            break
        values = [_stringify(value) for value in list(raw_row)[:MAX_COLS]]
        if len(list(raw_row)) > MAX_COLS:
            truncated = True
        max_cols = max(max_cols, len(values))
        non_empty += sum(1 for value in values if value != "")
        if non_empty > MAX_CELLS:
            truncated = True
            break
        output.append(values)
    return output, truncated, max_cols, non_empty


def _parse(path: str, extension: str) -> dict[str, Any]:
    suffix = extension.lower().lstrip(".")
    sheets: list[dict[str, Any]] = []
    truncated = False
    if suffix == "csv":
        raw = Path(path).read_bytes()
        text = raw.decode("utf-8-sig", errors="replace")
        rows, truncated, _, _ = _bounded_rows(csv.reader(io.StringIO(text)))
        sheets.append({"name": "CSV", "rows": rows, "startRow": 0, "startCol": 0})
    elif suffix == "xlsx":
        workbook = load_workbook(path, read_only=True, data_only=True, keep_links=False)
        try:
            for index, sheet in enumerate(workbook.worksheets):
                if index >= MAX_SHEETS:
                    truncated = True
                    break
                rows, sheet_truncated, _, _ = _bounded_rows(sheet.iter_rows(values_only=True))
                sheets.append({"name": sheet.title, "rows": rows, "startRow": 0, "startCol": 0})
                truncated = truncated or sheet_truncated
        finally:
            workbook.close()
    elif suffix == "xls":
        workbook = xlrd.open_workbook(path, on_demand=True, ragged_rows=True)
        try:
            for index, sheet in enumerate(workbook.sheets()):
                if index >= MAX_SHEETS:
                    truncated = True
                    break
                rows, sheet_truncated, _, _ = _bounded_rows(sheet.get_rows())
                sheets.append({"name": sheet.name, "rows": rows, "startRow": 0, "startCol": 0})
                truncated = truncated or sheet_truncated
        finally:
            workbook.release_resources()
    else:
        raise ValueError("unsupported spreadsheet type")
    return {"sheets": sheets, "truncated": truncated}


async def preview_spreadsheet(path: str | Path, extension: str) -> dict[str, Any]:
    loop = asyncio.get_running_loop()
    future = loop.run_in_executor(_POOL, _parse, str(path), extension)
    try:
        result = await asyncio.wait_for(future, timeout=PREVIEW_TIMEOUT_SECONDS)
    except asyncio.TimeoutError as exc:
        future.cancel()
        raise TimeoutError("spreadsheet preview timed out") from exc
    return result