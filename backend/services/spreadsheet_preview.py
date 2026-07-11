"""Bounded, isolated spreadsheet preview parsing."""
from __future__ import annotations

import asyncio
import csv
import io
import multiprocessing
from multiprocessing.connection import Connection
from pathlib import Path
from typing import Any

from openpyxl import load_workbook
import xlrd

from backend.core.config import settings

MAX_FILE_SIZE = 10 * 1024 * 1024
MAX_SHEETS = 20
MAX_ROWS = 10_000
MAX_COLS = 200
MAX_CELLS = 100_000
PREVIEW_TIMEOUT_SECONDS = 15
_CONCURRENCY = asyncio.Semaphore(max(1, settings.max_conversion_concurrency))


class SpreadsheetPreviewTooLarge(ValueError):
    """Raised when a spreadsheet exceeds the safe preview size limit."""


def _stringify(value: Any) -> str:
    if hasattr(value, "value"):
        value = value.value
    if value is None:
        return ""
    return str(value)


def _bounded_rows(rows: Any, remaining_cells: int) -> tuple[list[list[str]], bool, int]:
    output: list[list[str]] = []
    used_cells = 0
    truncated = False
    for row_index, raw_row in enumerate(rows):
        if row_index >= MAX_ROWS:
            truncated = True
            break
        raw_values = list(raw_row)
        if len(raw_values) > MAX_COLS:
            truncated = True
        values: list[str] = []
        for raw_value in raw_values[:MAX_COLS]:
            value = _stringify(raw_value)
            if value != "":
                if used_cells >= remaining_cells:
                    truncated = True
                    break
                used_cells += 1
            values.append(value)
        if truncated and len(values) < min(len(raw_values), MAX_COLS):
            break
        output.append(values)
    return output, truncated, used_cells


def _parse(path: str, extension: str) -> dict[str, Any]:
    suffix = extension.lower().lstrip(".")
    sheets: list[dict[str, Any]] = []
    truncated = False
    remaining_cells = MAX_CELLS

    def append_sheet(name: str, source_rows: Any) -> bool:
        nonlocal remaining_cells, truncated
        rows, sheet_truncated, used_cells = _bounded_rows(source_rows, remaining_cells)
        remaining_cells -= used_cells
        sheets.append({"name": name, "rows": rows, "startRow": 0, "startCol": 0})
        truncated = truncated or sheet_truncated
        return remaining_cells == 0

    if suffix == "csv":
        raw = Path(path).read_bytes()
        text = raw.decode("utf-8-sig", errors="replace")
        append_sheet("CSV", csv.reader(io.StringIO(text)))
    elif suffix == "xlsx":
        workbook = load_workbook(path, read_only=True, data_only=True, keep_links=False)
        try:
            for index, sheet in enumerate(workbook.worksheets):
                if index >= MAX_SHEETS:
                    truncated = True
                    break
                if append_sheet(sheet.title, sheet.iter_rows(values_only=True)):
                    truncated = True
                    break
        finally:
            workbook.close()
    elif suffix == "xls":
        workbook = xlrd.open_workbook(path, on_demand=True, ragged_rows=True)
        try:
            workbook_sheets = workbook.sheets()
            for index, sheet in enumerate(workbook_sheets):
                if index >= MAX_SHEETS:
                    truncated = True
                    break
                if append_sheet(sheet.name, sheet.get_rows()):
                    truncated = True
                    break
        finally:
            workbook.release_resources()
    else:
        raise ValueError("unsupported spreadsheet type")
    return {"sheets": sheets, "truncated": truncated}


def _parse_worker(path: str, extension: str, connection: Connection) -> None:
    try:
        connection.send((True, _parse(path, extension)))
    except Exception:
        connection.send((False, None))
    finally:
        connection.close()


async def preview_spreadsheet(path: str | Path, extension: str) -> dict[str, Any]:
    file_path = Path(path).resolve(strict=True)
    if file_path.stat().st_size > MAX_FILE_SIZE:
        raise SpreadsheetPreviewTooLarge("spreadsheet preview exceeds 10 MB")

    async with _CONCURRENCY:
        context = multiprocessing.get_context("spawn")
        parent_connection, child_connection = context.Pipe(duplex=False)
        process = context.Process(
            target=_parse_worker,
            args=(str(file_path), extension, child_connection),
            daemon=True,
        )
        process.start()
        child_connection.close()
        try:
            is_ready = await asyncio.to_thread(parent_connection.poll, PREVIEW_TIMEOUT_SECONDS)
            if not is_ready:
                process.terminate()
                await asyncio.to_thread(process.join, 2)
                if process.is_alive():
                    process.kill()
                    await asyncio.to_thread(process.join, 2)
                raise TimeoutError("spreadsheet preview timed out")
            succeeded, result = parent_connection.recv()
            await asyncio.to_thread(process.join, 2)
            if not succeeded or result is None:
                raise ValueError("spreadsheet preview failed")
            return result
        finally:
            parent_connection.close()
            if process.is_alive():
                process.terminate()
                process.join(timeout=2)
            process.close()
