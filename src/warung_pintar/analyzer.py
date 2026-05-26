"""Deterministic transaction analysis.

Semua angka di laporan dihitung di sini. LLM cuma render narrative dari output ini.
Pendekatan ini ngehindarin halusinasi angka — kalau LLM bilang "omzet 1.8 juta",
angka itu literally datang dari analyzer, bukan dari guess LLM.
"""
from __future__ import annotations

import csv
import statistics
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any


@dataclass
class Transaction:
    """One row from the warung transaction log."""
    timestamp: datetime
    product: str
    qty: int
    unit_price: int  # Rupiah, integer (no decimals in retail Indo)
    category: str

    @property
    def total(self) -> int:
        return self.qty * self.unit_price

    @property
    def hour(self) -> int:
        return self.timestamp.hour

    @property
    def day(self) -> date:
        return self.timestamp.date()


@dataclass
class ProductStats:
    """Aggregated stats for one product across the analysis window."""
    product: str
    category: str
    total_qty: int = 0
    total_revenue: int = 0
    txn_count: int = 0
    days_sold: set[date] = field(default_factory=set)
    last_sold: datetime | None = None

    @property
    def avg_daily_qty(self) -> float:
        n = max(1, len(self.days_sold))
        return self.total_qty / n

    @property
    def days_idle(self) -> int:
        if self.last_sold is None:
            return 999
        return (datetime.now() - self.last_sold).days


@dataclass
class DailyReport:
    """Structured insights for a single day. Feed this to LLM as JSON for narrative."""
    report_date: date
    total_revenue: int
    total_txns: int
    unique_products: int
    avg_basket_size: float

    # Comparison
    yesterday_revenue: int | None = None
    revenue_change_pct: float | None = None

    # Top movers (today)
    top_products: list[tuple[str, int, int]] = field(default_factory=list)
    # tuples: (product, qty_sold, revenue)

    # Hot hours
    hourly_distribution: dict[int, int] = field(default_factory=dict)
    peak_hour_range: tuple[int, int] | None = None
    peak_hour_share_pct: float = 0.0

    # Stock + slow movers (across full window, not just today)
    slow_movers: list[tuple[str, int, int]] = field(default_factory=list)
    # tuples: (product, qty_in_window, days_idle)

    # Restock predictions (rough heuristic — based on velocity)
    restock_warnings: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "report_date": self.report_date.isoformat(),
            "total_revenue_idr": self.total_revenue,
            "total_revenue_formatted": format_idr(self.total_revenue),
            "total_txns": self.total_txns,
            "unique_products": self.unique_products,
            "avg_basket_size_idr": round(self.avg_basket_size),
            "yesterday_revenue_idr": self.yesterday_revenue,
            "revenue_change_pct": self.revenue_change_pct,
            "top_products": [
                {"product": p, "qty_sold": q, "revenue_idr": r, "revenue_formatted": format_idr(r)}
                for p, q, r in self.top_products
            ],
            "peak_hour_range": (
                f"{self.peak_hour_range[0]:02d}:00-{self.peak_hour_range[1]:02d}:00"
                if self.peak_hour_range else None
            ),
            "peak_hour_share_pct": round(self.peak_hour_share_pct, 1),
            "slow_movers": [
                {"product": p, "qty_window": q, "days_idle": d}
                for p, q, d in self.slow_movers
            ],
            "restock_warnings": self.restock_warnings,
        }


def format_idr(amount: int | float) -> str:
    """Format integer/float as Indonesian Rupiah string. e.g. 1847500 → 'Rp 1.847.500'."""
    return f"Rp {int(amount):,}".replace(",", ".")


def load_transactions(csv_path: str | Path) -> list[Transaction]:
    """Load transactions from CSV with columns: timestamp,product,qty,unit_price,category."""
    txns: list[Transaction] = []
    with open(csv_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            try:
                ts = _parse_timestamp(row["timestamp"])
                txns.append(Transaction(
                    timestamp=ts,
                    product=row["product"].strip(),
                    qty=int(row["qty"]),
                    unit_price=int(row["unit_price"]),
                    category=row.get("category", "lain-lain").strip(),
                ))
            except (KeyError, ValueError) as e:
                # Skip malformed rows; warning via stderr is owner's concern not analysis
                continue
    return txns


def _parse_timestamp(s: str) -> datetime:
    """Try a few common formats: ISO, 'YYYY-MM-DD HH:MM', 'DD/MM/YYYY HH:MM'."""
    s = s.strip()
    fmts = ["%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M:%S", "%d/%m/%Y %H:%M", "%d-%m-%Y %H:%M"]
    for f in fmts:
        try:
            return datetime.strptime(s, f)
        except ValueError:
            continue
    # Last resort: ISO parse
    return datetime.fromisoformat(s)


def aggregate_products(txns: list[Transaction]) -> dict[str, ProductStats]:
    """Roll up per-product stats across the full window."""
    stats: dict[str, ProductStats] = {}
    for t in txns:
        s = stats.setdefault(t.product, ProductStats(product=t.product, category=t.category))
        s.total_qty += t.qty
        s.total_revenue += t.total
        s.txn_count += 1
        s.days_sold.add(t.day)
        if s.last_sold is None or t.timestamp > s.last_sold:
            s.last_sold = t.timestamp
    return stats


def analyze_day(
    txns: list[Transaction],
    target_date: date | None = None,
    *,
    full_window_txns: list[Transaction] | None = None,
    slow_mover_idle_days: int = 7,
    top_n: int = 5,
) -> DailyReport:
    """Build a DailyReport for `target_date`.

    `full_window_txns` is the whole CSV (used for slow-mover detection across history).
    If `target_date` is None, uses the most recent date present in `txns`.
    """
    if not txns:
        return DailyReport(report_date=date.today(), total_revenue=0, total_txns=0,
                           unique_products=0, avg_basket_size=0.0)

    full_window = full_window_txns or txns
    if target_date is None:
        target_date = max(t.day for t in txns)

    today_txns = [t for t in txns if t.day == target_date]
    yesterday = target_date - timedelta(days=1)
    yest_txns = [t for t in full_window if t.day == yesterday]

    # Headline numbers
    total_revenue = sum(t.total for t in today_txns)
    total_txns = len(today_txns)
    unique_products = len({t.product for t in today_txns})
    avg_basket = total_revenue / total_txns if total_txns else 0.0

    yesterday_revenue = sum(t.total for t in yest_txns) or None
    revenue_change_pct = None
    if yesterday_revenue:
        revenue_change_pct = round((total_revenue - yesterday_revenue) / yesterday_revenue * 100, 1)

    # Top movers today
    today_by_product: dict[str, list[int]] = defaultdict(lambda: [0, 0])  # qty, revenue
    for t in today_txns:
        today_by_product[t.product][0] += t.qty
        today_by_product[t.product][1] += t.total
    top_products = sorted(today_by_product.items(), key=lambda kv: kv[1][1], reverse=True)[:top_n]
    top_products_formatted = [(p, q, r) for p, (q, r) in top_products]

    # Hourly distribution + peak window (3-hour rolling)
    hourly: dict[int, int] = defaultdict(int)
    for t in today_txns:
        hourly[t.hour] += 1
    peak_hour_range = None
    peak_share_pct = 0.0
    if hourly and total_txns:
        # find the 3-hour window with the most txns
        best_start, best_count = 0, 0
        for start in range(0, 22):
            count = sum(hourly.get(h, 0) for h in range(start, start + 3))
            if count > best_count:
                best_start, best_count = start, count
        peak_hour_range = (best_start, best_start + 3)
        peak_share_pct = best_count / total_txns * 100

    # Slow movers: across full window, low total qty + idle for N days
    product_stats = aggregate_products(full_window)
    slow_movers_list = []
    today_dt = datetime.combine(target_date, datetime.min.time())
    for prod, ps in product_stats.items():
        days_since = (today_dt - ps.last_sold).days if ps.last_sold else 999
        if days_since >= slow_mover_idle_days and ps.total_qty <= 5:
            slow_movers_list.append((prod, ps.total_qty, days_since))
    slow_movers_list.sort(key=lambda x: x[2], reverse=True)

    # Restock warnings: products with high velocity that haven't sold today (rough heuristic)
    restock = []
    for prod, ps in product_stats.items():
        if ps.avg_daily_qty < 2:
            continue  # not high-velocity, skip
        if ps.last_sold and ps.last_sold.date() == target_date:
            continue  # sold today, fine
        restock.append({
            "product": prod,
            "category": ps.category,
            "avg_daily_qty": round(ps.avg_daily_qty, 1),
            "days_idle": (today_dt - ps.last_sold).days if ps.last_sold else 999,
            "reason": f"velocity {ps.avg_daily_qty:.1f}/hari, hari ini ga ada transaksi",
        })
    restock.sort(key=lambda r: -r["avg_daily_qty"])
    restock = restock[:5]

    return DailyReport(
        report_date=target_date,
        total_revenue=total_revenue,
        total_txns=total_txns,
        unique_products=unique_products,
        avg_basket_size=avg_basket,
        yesterday_revenue=yesterday_revenue,
        revenue_change_pct=revenue_change_pct,
        top_products=top_products_formatted,
        hourly_distribution=dict(hourly),
        peak_hour_range=peak_hour_range,
        peak_hour_share_pct=peak_share_pct,
        slow_movers=slow_movers_list[:5],
        restock_warnings=restock,
    )
