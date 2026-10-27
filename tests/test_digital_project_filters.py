"""Exercise year filtering against real date rows without the application database."""

import asyncio
from datetime import date
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from sqlalchemy import create_engine

from main import app  # Register all related ORM models.
from backend.crud.digital_project import list_digital_projects
from backend.models.digital_project import DigitalProject


@pytest.mark.parametrize("filters,expected", [
    ({}, [1, 2, 3, 4]),
    ({"start_year": 2026}, [1, 2]),
    ({"end_year": 2027}, [2, 3]),
    ({"start_year": 2026, "end_year": 2027}, [2]),
    ({"start_year": 2026, "end_year": 2026}, [1]),
    ({"start_year": 2028}, []),
    ({"start_year": 2026, "keyword": "Alpha"}, [1]),
    ({"keyword": "Acme"}, [2]),
    ({"keyword": "Hidden System"}, []),
    ({"keyword": "Internal Progress"}, []),
    ({"keyword": "   "}, [1, 2, 3, 4]),
])
def test_project_year_filters(filters, expected) -> None:
    engine = create_engine("sqlite://")
    DigitalProject.__table__.create(engine)
    rows = [
        (1, "Alpha", date(2026, 1, 1), date(2026, 12, 31), False),
        (2, "Beta", date(2026, 12, 31), date(2027, 1, 1), False),
        (3, "Gamma", date(2025, 12, 31), date(2027, 12, 31), False),
        (4, "Undated", None, None, False),
        (5, "Deleted", date(2026, 6, 1), date(2027, 6, 1), True),
    ]
    with engine.begin() as connection:
        connection.execute(DigitalProject.__table__.insert(), [
            dict(
                id=id_,
                project_name=name,
                construction_unit_id=1,
                start_date=start,
                end_date=end,
                vendor="Acme Vendor" if id_ == 2 else None,
                system_intro="Hidden System Keyword" if id_ == 3 else None,
                project_progress="Internal Progress Keyword" if id_ == 4 else None,
                is_deleted=deleted,
                sort_order=id_,
            )
            for id_, name, start, end, deleted in rows
        ])

        async def execute(query):
            # Execute the production filter/order clauses, selecting only IDs.
            ids = connection.execute(query.with_only_columns(DigitalProject.id)).scalars().all()
            result = Mock()
            result.scalars.return_value.unique.return_value.all.return_value = ids
            return result

        assert asyncio.run(list_digital_projects(SimpleNamespace(execute=execute), **filters)) == expected
    engine.dispose()


def test_year_query_parameters_are_bounded() -> None:
    params = app.openapi()["paths"]["/api/v1/digital-projects"]["get"]["parameters"]
    for name in ("start_year", "end_year"):
        parameter = next(item for item in params if item["name"] == name)
        integer_schema = next(item for item in parameter["schema"]["anyOf"] if item["type"] == "integer")
        assert integer_schema["minimum"] == 1
        assert integer_schema["maximum"] == 9999
        assert parameter["required"] is False
