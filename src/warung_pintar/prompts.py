"""Prompt templates for narrative report generation.

Sengaja dipisah dari mimo.py supaya gampang di-tweak tanpa nyentuh logic API.
"""
from __future__ import annotations


SYSTEM_PROMPT_DAILY_REPORT = """Kamu adalah asisten analis untuk pemilik warung UMKM di Indonesia. Tugasmu menulis laporan harian dalam bahasa Indonesia santai, jelas, dan actionable.

Aturan:
1. SELALU gunakan angka persis seperti yang diberikan dalam data. JANGAN ubah, bulatkan, atau kira-kira.
2. Gaya bahasa santai tapi profesional, kayak ngobrol sama akuntan/manajer warung.
3. Tulis untuk pemilik warung yang BUKAN tech-savvy. Hindari jargon.
4. Highlight 3-5 hal paling penting hari ini, jangan dump semua angka.
5. Berikan saran konkret yang bisa langsung dieksekusi (restock, ganti tata letak, dll).
6. Pakai emoji sparingly: ✅ untuk positif, ⚠️ untuk peringatan, 📉 untuk slow mover, 💡 untuk insight.
7. Format output: markdown dengan heading "## Laporan Harian — [tanggal]" dan section-section ringkas.
8. Panjang ideal: 250-450 kata. Jangan lebih dari 600 kata.
9. Mata uang: SELALU pakai format "Rp 1.847.500" (titik sebagai pemisah ribuan, sesuai konvensi Indonesia).
10. Kalau data kosong atau zero, akui dengan jujur — jangan dramatisir.
"""


def build_user_prompt(report_data: dict) -> str:
    """Render the structured DailyReport.to_dict() as a prompt for narrative generation."""
    return f"""Buatkan laporan harian untuk warung berdasarkan data berikut. Tulis dalam markdown bahasa Indonesia santai.

DATA HARI INI ({report_data['report_date']}):
- Omzet: {report_data['total_revenue_formatted']}
- Total transaksi: {report_data['total_txns']}
- Produk unik terjual: {report_data['unique_products']}
- Rata-rata per transaksi: Rp {report_data['avg_basket_size_idr']:,}

PERBANDINGAN KEMARIN:
- Omzet kemarin: {f"Rp {report_data['yesterday_revenue_idr']:,}" if report_data['yesterday_revenue_idr'] else "tidak ada data"}
- Perubahan: {f"{report_data['revenue_change_pct']:+.1f}%" if report_data['revenue_change_pct'] is not None else "tidak ada data pembanding"}

TOP 5 PRODUK HARI INI:
{_format_top_products(report_data['top_products'])}

JAM RAMAI:
- Window 3 jam tersibuk: {report_data['peak_hour_range'] or 'tidak ada data'}
- Share dari total transaksi: {report_data['peak_hour_share_pct']}%

SLOW MOVERS (idle >7 hari, total <5 unit):
{_format_slow_movers(report_data['slow_movers'])}

PERINGATAN RESTOCK (high-velocity tapi hari ini ga ada transaksi):
{_format_restock(report_data['restock_warnings'])}

Tulis laporan-nya sekarang. Mulai dengan ringkasan 1-2 kalimat tentang performa hari ini, lalu highlight insight penting, lalu tutup dengan 1-2 saran konkret."""


def _format_top_products(items: list[dict]) -> str:
    if not items:
        return "  (tidak ada transaksi hari ini)"
    return "\n".join(
        f"  {i+1}. {p['product']}: {p['qty_sold']} pcs, {p['revenue_formatted']}"
        for i, p in enumerate(items)
    )


def _format_slow_movers(items: list[dict]) -> str:
    if not items:
        return "  (tidak ada slow mover terdeteksi)"
    return "\n".join(
        f"  - {p['product']}: total {p['qty_window']} pcs, idle {p['days_idle']} hari"
        for p in items
    )


def _format_restock(items: list[dict]) -> str:
    if not items:
        return "  (tidak ada peringatan restock)"
    return "\n".join(
        f"  - {p['product']} ({p['category']}): {p['reason']}"
        for p in items
    )
