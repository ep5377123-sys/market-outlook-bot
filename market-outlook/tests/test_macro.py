from datetime import date

import pandas as pd
import pytest

import outlook
from fakes import FakeFred


def series(values, dates):
    return pd.Series(values, index=pd.to_datetime(dates))


def test_delta_is_latest_minus_previous():
    values = series([4.10, 4.25], ["2026-12-03", "2026-12-04"])

    delta = outlook.macro_delta("DGS10", "10Y Treasury", values)

    assert delta.value == pytest.approx(4.25)
    assert delta.change == pytest.approx(0.15)
    assert delta.observed == date(2026, 12, 4)


def test_delta_skips_missing_observations():
    values = series([4.10, 4.20, float("nan")], ["2026-12-02", "2026-12-03", "2026-12-04"])

    delta = outlook.macro_delta("DGS10", "10Y Treasury", values)

    assert delta.observed == date(2026, 12, 3)
    assert delta.change == pytest.approx(0.10)


def test_monthly_series_compares_previous_month():
    values = series([4.33, 4.08], ["2026-10-01", "2026-11-01"])

    delta = outlook.macro_delta("FEDFUNDS", "Fed Funds", values)

    assert delta.change == pytest.approx(-0.25)
    assert delta.observed == date(2026, 11, 1)


@pytest.mark.parametrize("values", [[], [4.1], [4.1, float("nan")]])
def test_delta_needs_two_observations(values):
    dates = ["2026-12-03", "2026-12-04"][: len(values)]

    with pytest.raises(ValueError):
        outlook.macro_delta("DGS10", "10Y Treasury", series(values, dates))


def test_fetch_macro_passes_start_date_and_keeps_order():
    fred = FakeFred({
        "DGS10": series([4.1, 4.2], ["2026-12-03", "2026-12-04"]),
        "VIXCLS": series([15.0, 17.5], ["2026-12-03", "2026-12-04"]),
    })

    deltas = outlook.fetch_macro(fred, {"DGS10": "10Y", "VIXCLS": "VIX"}, date(2026, 8, 9))

    assert [delta.series_id for delta in deltas] == ["DGS10", "VIXCLS"]
    assert fred.calls == [("DGS10", date(2026, 8, 9)), ("VIXCLS", date(2026, 8, 9))]


def test_fetch_macro_skips_failed_series_and_logs(caplog):
    fred = FakeFred({
        "DGS10": ValueError("Bad Request. The series does not exist."),
        "DGS2": series([4.0], ["2026-12-04"]),
        "VIXCLS": series([15.0, 17.5], ["2026-12-03", "2026-12-04"]),
    })

    deltas = outlook.fetch_macro(fred, {"DGS10": "10Y", "DGS2": "2Y", "VIXCLS": "VIX"}, date(2026, 8, 9))

    assert [delta.series_id for delta in deltas] == ["VIXCLS"]
    assert "FRED series DGS10 failed" in caplog.text
    assert "FRED series DGS2 failed" in caplog.text
