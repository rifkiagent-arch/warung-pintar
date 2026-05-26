# 🛒 Warung Pintar

> AI-powered mini-POS analyzer untuk warung UMKM Indonesia.
> Powered by **Xiaomi MiMo** untuk laporan harian bahasa Indonesia yang grounded di data transaksi nyata.

[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Powered by MiMo](https://img.shields.io/badge/Powered%20by-Xiaomi%20MiMo-FF6900.svg)](https://platform.xiaomimimo.com/)

---

## Apa ini

`warung-pintar` adalah CLI tool yang baca log transaksi warung (CSV) terus generate **laporan harian bahasa Indonesia** yang langsung bisa dikasih ke pemilik warung. Bukan dashboard penuh angka — laporan narrative seperti ngobrol sama akuntan/manajer.

**Contoh output:**
```
=== LAPORAN HARIAN — Warung Bu Sumi (26 Mei 2026) ===

Hari ini omzet Rp 1.847.500 dari 87 transaksi, naik 12% dari kemarin.
Yang paling laku tetap Indomie Goreng (38 dus) dan Aqua 600ml (52 botol).

⚠️ Stok kritis: Beras 5kg tinggal 3 sak — biasanya hari sabtu permintaan
   naik 30%, sebaiknya restock sebelum Jumat sore.

📉 Slow mover: Sabun cuci piring merek X cuma laku 2 botol seminggu —
   pertimbangkan ganti merek atau diskon clearance.

💡 Insight: Jam ramai 16:00-19:00 (42% dari total transaksi). Kalau
   bisa siapkan stok berair (Aqua, Teh kotak) di rak depan jam segitu.

📊 Detail produk:
   ...
```

Output narrative-nya di-generate sama **MiMo** (Xiaomi's reasoning model) yang sudah grounded di data hasil analisis lokal. Jadi angka-angkanya akurat (dihitung Python deterministik), tapi gaya bahasanya natural Indonesia (di-render LLM).

## Kenapa pakai MiMo?

UMKM warung di Indonesia kebanyakan **bukan tech-savvy**. Dashboard angka ga kebaca. Yang dibutuhkan: laporan bahasa Indonesia santai yang bisa dibaca sambil minum kopi. Beberapa kelebihan MiMo untuk use-case ini:

1. **Bahasa Indonesia natural** — tone-nya santai, ga kaku kayak terjemahan.
2. **Murah** — token plan MiMo cocok untuk batch-process ribuan warung per hari.
3. **Cepat** — first-token latency MiMo enak buat batch, ga keluhan throughput.
4. **OpenAI-compat** — drop-in replacement, pake `OPENAI_BASE_URL` env aja.

Pilihan model fallback ke **Claude Sonnet** kalau MiMo lagi rate-limit atau butuh extra reasoning.

## Install

```bash
pip install warung-pintar
# atau dari source:
git clone https://github.com/rifkiagent-arch/warung-pintar.git
cd warung-pintar
pip install -e .
```

## Setup MiMo API

1. Daftar di [Xiaomi MiMo Open Platform](https://platform.xiaomimimo.com/)
2. Generate API key
3. Set env:
   ```bash
   export MIMO_API_KEY=your-key-here
   export MIMO_BASE_URL=https://api.xiaomimimo.com/v1   # default
   export MIMO_MODEL=mimo-v2.5-flash                     # atau mimo-v2.5-pro
   ```

Optional fallback:
```bash
export ANTHROPIC_API_KEY=your-claude-key
```

## Pakai

### Quick start (sample data)

```bash
warung report examples/transactions.csv
```

### CSV format yang diterima

```csv
timestamp,product,qty,unit_price,category
2026-05-26 07:14,Indomie Goreng,2,3500,makanan_instan
2026-05-26 07:18,Aqua 600ml,1,4000,minuman
2026-05-26 07:18,Beras 5kg,1,68000,bahan_pokok
...
```

### Mode lain

```bash
# Laporan harian (default)
warung report transactions.csv

# Laporan mingguan
warung report transactions.csv --period weekly

# Hanya analisis tanpa LLM (cepat, ga keluar token)
warung analyze transactions.csv --no-llm

# Output ke file (untuk arsip)
warung report transactions.csv --output laporan-26mei.md

# Cek stok kritis aja (untuk restock alert via cron)
warung restock-alert transactions.csv --threshold 5

# Pake provider lain (claude, openai, openrouter)
warung report transactions.csv --provider claude
```

## Arsitektur

```
┌──────────────────┐
│  CSV transaksi   │
└────────┬─────────┘
         │
         ▼
┌──────────────────┐     deterministic, no LLM
│  analyzer.py     │  ─  hitung omzet, top movers,
│  (pure Python)   │     slow stock, jam ramai,
└────────┬─────────┘     restock prediction
         │
         ▼
┌──────────────────┐
│  Structured      │
│  insights (JSON) │
└────────┬─────────┘
         │
         ▼
┌──────────────────┐     OpenAI-compat call
│  MiMo / Claude   │  ─  prompt: "Tulis laporan
│  (narrative gen) │     harian gaya bahasa
└────────┬─────────┘     Indonesia santai..."
         │
         ▼
┌──────────────────┐
│  Markdown report │
└──────────────────┘
```

**Key idea:** semua hitungan numerik dilakukan di Python (akurat, audit-able). LLM cuma narrative renderer — input-nya structured JSON, output-nya markdown bahasa Indonesia. Ini ngehindarin halusinasi angka.

## Roadmap

- [x] CSV ingest + analisis dasar
- [x] MiMo + Claude fallback
- [x] Laporan harian markdown
- [ ] Laporan PDF (untuk print / WhatsApp share)
- [ ] Webhook integration (auto-send ke WhatsApp pemilik via Baileys)
- [ ] Multi-warung dashboard (rollup ke owner satu desa)
- [ ] Voice report (TTS bahasa Indonesia, untuk yang tidak melek baca)
- [ ] Integrasi langsung dengan Mokapos / Pawoon API

## Kontribusi

Issue dan PR welcome. Project ini dibikin sebagai bagian dari ekosistem `Hermes Agent` skill collection — bagian dari workflow yang ngolah data UMKM Indonesia menjadi insight actionable.

## License

MIT — see [LICENSE](LICENSE).

---

_Dibuat untuk komunitas warung Indonesia. Powered by [Xiaomi MiMo](https://mimo.xiaomi.com/)._
