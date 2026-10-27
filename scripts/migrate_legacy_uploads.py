"""Migrate project-local legacy uploads to the configured digital-project folder.

The script copies and SHA-256 verifies files before changing database paths.  It
backs up affected attachment rows, updates their stored paths in one database
transaction, verifies the new files, and only then removes old copies.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import shutil
from datetime import datetime
from pathlib import Path

from sqlalchemy import text

from backend.core.database import engine


PROJECT_ROOT = Path(__file__).resolve().parents[1]
LEGACY_ROOT = PROJECT_ROOT / "uploads"
TARGET_ROOT = Path(r"D:\uploads\digital-projects")
BACKUP_ROOT = PROJECT_ROOT / "backups"
ATTACHMENT_TABLES = (
    "progress_log_attachments",
    "digital_project_attachments",
    "digital_project_outcome_attachments",
)


def file_hash(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def resolve_stored_path(value: str) -> Path:
    path = Path(value)
    return (path if path.is_absolute() else PROJECT_ROOT / path).resolve()


async def migrate(dry_run: bool) -> None:
    legacy_files = sorted(path for path in LEGACY_ROOT.rglob("*") if path.is_file())
    if not legacy_files:
        print("No legacy files found; nothing to migrate.")
        return

    targets = {source.resolve(): TARGET_ROOT / source.name for source in legacy_files}
    duplicate_targets = [target for target in targets.values() if target.exists()]
    if duplicate_targets:
        raise RuntimeError(f"Target files already exist: {duplicate_targets}")

    records: list[dict[str, object]] = []
    async with engine.connect() as connection:
        for table in ATTACHMENT_TABLES:
            rows = await connection.execute(text(f"SELECT id, file_path FROM {table}"))
            for row in rows.mappings():
                source = resolve_stored_path(str(row["file_path"]))
                if source in targets:
                    records.append({"table": table, "id": row["id"], "file_path": row["file_path"], "source": source})

        print(f"Legacy files: {len(legacy_files)}")
        print(f"Database references to update: {len(records)}")
        if dry_run:
            return

    BACKUP_ROOT.mkdir(exist_ok=True)
    backup_path = BACKUP_ROOT / f"legacy-upload-paths-{datetime.now():%Y%m%d-%H%M%S}.json"
    backup_path.write_text(
        json.dumps(
            [{key: value for key, value in record.items() if key != "source"} for record in records],
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    TARGET_ROOT.mkdir(parents=True, exist_ok=True)
    for source, target in targets.items():
        shutil.copy2(source, target)
        if source.stat().st_size != target.stat().st_size or file_hash(source) != file_hash(target):
            raise RuntimeError(f"File verification failed: {source}")

    try:
        async with engine.begin() as connection:
            for record in records:
                await connection.execute(
                    text(f"UPDATE {record['table']} SET file_path = :file_path WHERE id = :id"),
                    {"file_path": str(targets[record["source"]]), "id": record["id"]},
                )
    except Exception:
        for target in targets.values():
            target.unlink(missing_ok=True)
        raise

    missing = [target for target in targets.values() if not target.is_file()]
    if missing:
        raise RuntimeError(f"Migration verification failed; missing targets: {missing}")

    for source in targets:
        source.unlink()
    for directory in sorted(LEGACY_ROOT.rglob("*"), reverse=True):
        if directory.is_dir():
            directory.rmdir()

    print(f"Migration complete. Database path backup: {backup_path}")


async def main(dry_run: bool) -> None:
    try:
        await migrate(dry_run)
    finally:
        await engine.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    asyncio.run(main(args.dry_run))
