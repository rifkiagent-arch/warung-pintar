"""Tests for prompt builder. Stable output → safe to refactor system prompt."""
from __future__ import annotations

from warung_pintar.prompts import build_user_prompt


def test_build_user_prompt_full() -> None:
    data = {
        "report_date": "2026-05-26",
        "total_revenue_formatted": "Rp 1.847.500",
        "total_revenue_idr": 1847500,
        "total_txns": 87,
        "unique_products": 14,
        "avg_basket_size_idr": 21235,
        "yesterday_revenue_idr": 1650000,
        "revenue_change_pct": 12.0,
        "top_products": [
            {"product": "Indomie Goreng", "qty_sold": 38, "revenue_idr": 133000, "revenue_formatted": "Rp 133.000"},
        ],
        "peak_hour_range": "16:00-19:00",
        "peak_hour_share_pct": 42.0,
        "slow_movers": [
            {"product": "Sabun X", "qty_window": 2, "days_idle": 8},
        ],
        "restock_warnings": [
            {"product": "Beras 5kg", "category": "bahan_pokok",
             "avg_daily_qty": 3.0, "days_idle": 1,
             "reason": "velocity 3.0/hari, hari ini ga ada transaksi"},
        ],
    }
    prompt = build_user_prompt(data)
    assert "2026-05-26" in prompt
    assert "Rp 1.847.500" in prompt
    assert "Indomie Goreng" in prompt
    assert "16:00-19:00" in prompt
    assert "Sabun X" in prompt
    assert "Beras 5kg" in prompt
    # Must signal +12.0% change
    assert "+12.0%" in prompt


def test_build_user_prompt_empty_lists() -> None:
    data = {
        "report_date": "2026-05-26",
        "total_revenue_formatted": "Rp 0",
        "total_revenue_idr": 0,
        "total_txns": 0,
        "unique_products": 0,
        "avg_basket_size_idr": 0,
        "yesterday_revenue_idr": None,
        "revenue_change_pct": None,
        "top_products": [],
        "peak_hour_range": None,
        "peak_hour_share_pct": 0.0,
        "slow_movers": [],
        "restock_warnings": [],
    }
    prompt = build_user_prompt(data)
    # Should not crash, should signal "tidak ada"
    assert "tidak ada" in prompt.lower()


def test_build_user_prompt_no_yesterday_comparison() -> None:
    data = {
        "report_date": "2026-05-26",
        "total_revenue_formatted": "Rp 100.000",
        "total_revenue_idr": 100000,
        "total_txns": 5,
        "unique_products": 3,
        "avg_basket_size_idr": 20000,
        "yesterday_revenue_idr": None,
        "revenue_change_pct": None,
        "top_products": [],
        "peak_hour_range": None,
        "peak_hour_share_pct": 0.0,
        "slow_movers": [],
        "restock_warnings": [],
    }
    prompt = build_user_prompt(data)
    assert "tidak ada data" in prompt.lower()
