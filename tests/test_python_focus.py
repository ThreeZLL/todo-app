from datetime import date

from backend.crud.python_focus import DAILY_TARGET_SECONDS, build_ledger


def test_debt_rolls_forward_and_extra_cannot_prepay_future_days() -> None:
    start = date(2026, 8, 1)
    ledger = build_ledger(start, date(2026, 8, 3), {
        start: 1800,
        date(2026, 8, 2): 7200,
        date(2026, 8, 3): DAILY_TARGET_SECONDS,
    })

    assert ledger[0].debt_seconds == 1800
    assert ledger[1].debt_seconds == 0
    assert ledger[1].extra_seconds == 1800
    assert ledger[2].opening_debt_seconds == 0
    assert ledger[2].debt_seconds == 0


def test_debt_accumulates_on_missed_days() -> None:
    ledger = build_ledger(date(2026, 8, 1), date(2026, 8, 3), {})

    assert [item.debt_seconds for item in ledger] == [3600, 7200, 10800]
