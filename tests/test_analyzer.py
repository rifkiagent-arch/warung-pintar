"""Tests untuk analyzer (deterministic, no LLM)."""
from __future__ import annotations

from datetime import date, datetime
from pathlib import Path

import pytest

from warung_pintar.analyzer import (
    DailyReport,
    Transaction,
    aggregate_products,
    analyze_day,
    format_idr,
    load_transactions,
)


@pytest.fixture
def sample_csv(tmp_path: Path) -> Path:
    p = tmp_path / "sample.csv"
    p.write_text(
        "timestamp,product,qty,unit_price,category\n"
        "2026-05-26 07:00,Indomie Goreng,3,3500,makanan_instan\n"
        "2026-05-26 08:00,Aqua 600ml,2,4000,minuman\n"
        "2026-05-26 09:00,Indomie Goreng,2,3500,makanan_instan\n"
        "2026-05-25 18:00,Indomie Goreng,5,3500,makanan_instan\n"
    )
    return p


def test_format_idr() -> None:
    assert format_idr(1847500) == "Rp 1.847.500"
    assert format_idr(0) == "Rp 0"
    assert format_idr(1000) == "Rp 1.000"


def test_load_transactions_basic(sample_csv: Path) -> None:
    txns = load_transactions(sample_csv)
    assert len(txns) == 4
    assert txns[0].product == "Indomie Goreng"
    assert txns[0].qty == 3
    assert txns[0].total == 10500


def test_load_transactions_skips_malformed(tmp_path: Path) -> None:
    p = tmp_path / "bad.csv"
    p.write_text(
        "timestamp,product,qty,unit_price,category\n"
        "2026-05-26 07:00,Indomie,3,3500,makanan\n"
        "BADROW,Aqua,not_a_number,4000,minuman\n"
        "2026-05-26 08:00,Teh,1,5000,minuman\n"
    )
    txns = load_transactions(p)
    assert len(txns) == 2  # malformed row skipped
    assert {t.product for t in txns} == {"Indomie", "Teh"}


def test_aggregate_products(sample_csv: Path) -> None:
    txns = load_transactions(sample_csv)
    stats = aggregate_products(txns)
    assert "Indomie Goreng" in stats
    indomie = stats["Indomie Goreng"]
    assert indomie.total_qty == 10  # 3+2+5
    assert indomie.total_revenue == 35000
    assert indomie.txn_count == 3
    assert len(indomie.days_sold) == 2


def test_analyze_day_picks_latest_by_default(sample_csv: Path) -> None:
    txns = load_transactions(sample_csv)
    rep = analyze_day(txns, full_window_txns=txns)
    # Latest day in fixture is 2026-05-26
    assert rep.report_date == date(2026, 5, 26)
    # Today: 3 txns (Indomie 3+2 + Aqua 2)
    assert rep.total_txns == 3
    # Revenue: 10500 + 8000 + 7000 = 25500
    assert rep.total_revenue == 25500


def test_analyze_day_revenue_change_pct(sample_csv: Path) -> None:
    txns = load_transactions(sample_csv)
    rep = analyze_day(txns, full_window_txns=txns)
    # Yesterday: 5 * 3500 = 17500
    # Today: 25500
    # Change: (25500 - 17500) / 17500 * 100 = ~45.7%
    assert rep.yesterday_revenue == 17500
    assert rep.revenue_change_pct == pytest.approx(45.7, abs=0.5)


def test_analyze_day_top_products_sorted_by_revenue(sample_csv: Path) -> None:
    txns = load_transactions(sample_csv)
    rep = analyze_day(txns, full_window_txns=txns)
    # Today's products: Indomie (5 pcs, 17500), Aqua (2 pcs, 8000)
    assert len(rep.top_products) == 2
    assert rep.top_products[0][0] == "Indomie Goreng"
    assert rep.top_products[0][1] == 5  # qty
    assert rep.top_products[0][2] == 17500  # revenue


def test_analyze_day_empty_txns_safe() -> None:
    rep = analyze_day([], full_window_txns=[])
    assert rep.total_revenue == 0
    assert rep.total_txns == 0
    assert rep.top_products == []


def test_analyze_day_no_yesterday_data(tmp_path: Path) -> None:
    p = tmp_path / "single_day.csv"
    p.write_text(
        "timestamp,product,qty,unit_price,category\n"
        "2026-05-26 07:00,Indomie,1,3500,makanan\n"
    )
    txns = load_transactions(p)
    rep = analyze_day(txns, full_window_txns=txns)
    assert rep.yesterday_revenue is None
    assert rep.revenue_change_pct is None


def test_dailyreport_to_dict_serializable(sample_csv: Path) -> None:
    import json
    txns = load_transactions(sample_csv)
    rep = analyze_day(txns, full_window_txns=txns)
    d = rep.to_dict()
    # Must be JSON-serializable
    s = json.dumps(d, ensure_ascii=False)
    assert "Rp" in s  # formatted IDR present
    assert d["total_revenue_idr"] == 25500
    assert d["total_revenue_formatted"] == "Rp 25.500"
