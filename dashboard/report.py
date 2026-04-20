"""
Dashboard Raporu — OfficeAssistant

Kullanım:
    python dashboard/report.py                        # Bugünün raporu
    python dashboard/report.py 2025-01-15             # Belirli gün
    python dashboard/report.py --list                 # Mevcut log dosyaları

Çıktı: logs/ klasöründe HTML dosyası (tarayıcıda açılır)
"""

import os
import sys
import csv
import webbrowser
from datetime import datetime, timedelta
from collections import defaultdict
from pathlib import Path
PROJECT_ROOT = Path(__file__).parent.parent  # dashboard/ değil, proje kökü

# ── Sabitler ────────────────────────────────────────────────────────────────

DURUM_RENK = {
    "CALISMA":   "#1D9E75",  # yeşil
    "DIKKAT":    "#EF9F27",  # amber
    "UYARI":     "#E24B4A",  # kırmızı
    "MOLA":      "#378ADD",  # mavi
    "UZUN_MOLA": "#534AB7",  # mor
}

DURUM_TR = {
    "CALISMA":   "Çalışma",
    "DIKKAT":    "Dikkat",
    "UYARI":     "Uyarı",
    "MOLA":      "Mola",
    "UZUN_MOLA": "Uzun Mola",
}


# ── CSV Okuma ────────────────────────────────────────────────────────────────

def find_log_file(tarih: str) -> str:
    log_dir = PROJECT_ROOT / "logs"
    filepath = log_dir / f"session_{tarih}.csv"
    if not filepath.exists():
        raise FileNotFoundError(f"Log dosyası bulunamadı: {filepath}")
    return str(filepath)


def list_logs() -> list:
    log_dir = PROJECT_ROOT / "logs"
    if not log_dir.exists():
        return []
    files = [f.name for f in log_dir.glob("session_*.csv")]
    return sorted(files, reverse=True)


def load_csv(filepath: str) -> list[dict]:
    rows = []
    with open(filepath, encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            try:
                row["dt"] = datetime.strptime(row["timestamp"], "%Y-%m-%d %H:%M:%S")
                row["postur_aci"] = int(row["postur_aci"])
                row["sapma_yuzde"] = int(row["sapma_yuzde"])
                row["fps"] = int(row["fps"])
                rows.append(row)
            except (ValueError, KeyError):
                continue
    return rows


# ── İstatistik Hesaplama ─────────────────────────────────────────────────────

def compute_stats(rows: list[dict]) -> dict:
    if not rows:
        return {}

    toplam_kayit = len(rows)
    baslangic = rows[0]["dt"]
    bitis = rows[-1]["dt"]
    toplam_sure_dk = (bitis - baslangic).total_seconds() / 60

    # Durum süreleri (her kayıt ~1 saniye)
    durum_sayac = defaultdict(int)
    for r in rows:
        durum_sayac[r["durum"]] += 1

    calisma_sn  = durum_sayac.get("CALISMA", 0)
    dikkat_sn   = durum_sayac.get("DIKKAT", 0)
    uyari_sn    = durum_sayac.get("UYARI", 0)
    mola_sn     = durum_sayac.get("MOLA", 0) + durum_sayac.get("UZUN_MOLA", 0)

    # Postür açısı (sadece aktif kayıtlar)
    aktif = [r for r in rows if r["durum"] in ("CALISMA", "DIKKAT", "UYARI")]
    postur_aci_ort = (
        sum(r["postur_aci"] for r in aktif) / len(aktif) if aktif else 0
    )

    # Saate göre çalışma yoğunluğu
    saat_durum = defaultdict(lambda: defaultdict(int))
    for r in rows:
        saat = r["dt"].hour
        saat_durum[saat][r["durum"]] += 1

    # Uyarı zamanları (UYARI durumuna ilk geçişler)
    uyari_zamanlari = []
    onceki_durum = None
    for r in rows:
        if r["durum"] == "UYARI" and onceki_durum != "UYARI":
            uyari_zamanlari.append(r["dt"].strftime("%H:%M"))
        onceki_durum = r["durum"]

    # Yüz yönü dağılımı
    yon_sayac = defaultdict(int)
    for r in rows:
        yon_sayac[r["yuz_yonu"]] += 1

    # Head tilt
    tilt_sayac = defaultdict(int)
    for r in rows:
        tilt_sayac[r["head_tilt"]] += 1

    # Odak skoru (0-100)
    # Formül: çalışma süresi / (çalışma + dikkat + uyarı) * 100
    toplam_aktif = calisma_sn + dikkat_sn + uyari_sn
    odak_skoru = int((calisma_sn / toplam_aktif * 100) if toplam_aktif > 0 else 0)

    return {
        "baslangic": baslangic.strftime("%H:%M"),
        "bitis": bitis.strftime("%H:%M"),
        "toplam_sure_dk": int(toplam_sure_dk),
        "calisma_sn": calisma_sn,
        "dikkat_sn": dikkat_sn,
        "uyari_sn": uyari_sn,
        "mola_sn": mola_sn,
        "postur_aci_ort": round(postur_aci_ort, 1),
        "saat_durum": dict(saat_durum),
        "uyari_zamanlari": uyari_zamanlari,
        "yon_sayac": dict(yon_sayac),
        "tilt_sayac": dict(tilt_sayac),
        "odak_skoru": odak_skoru,
        "toplam_kayit": toplam_kayit,
    }


def dk_fmt(sn: int) -> str:
    """Saniyeyi 'X sa Y dk' formatına çevirir."""
    if sn < 60:
        return f"{sn} sn"
    dk = sn // 60
    if dk < 60:
        return f"{dk} dk"
    return f"{dk // 60} sa {dk % 60} dk"


# ── HTML Üretimi ─────────────────────────────────────────────────────────────

def render_html(stats: dict, tarih: str) -> str:
    s = stats

    # Pasta grafik için veri
    pie_labels = []
    pie_values = []
    pie_colors = []
    for durum, sn in [
        ("CALISMA", s["calisma_sn"]),
        ("DIKKAT",  s["dikkat_sn"]),
        ("UYARI",   s["uyari_sn"]),
        ("MOLA",    s["mola_sn"]),
    ]:
        if sn > 0:
            pie_labels.append(DURUM_TR[durum])
            pie_values.append(sn)
            pie_colors.append(DURUM_RENK[durum])

    # Saatlik çubuk grafik için veri
    saatler = sorted(s["saat_durum"].keys())
    saat_calisma = [s["saat_durum"].get(sa, {}).get("CALISMA", 0) for sa in saatler]
    saat_dikkat  = [s["saat_durum"].get(sa, {}).get("DIKKAT",  0) + s["saat_durum"].get(sa, {}).get("UYARI", 0) for sa in saatler]
    saat_mola    = [s["saat_durum"].get(sa, {}).get("MOLA",    0) + s["saat_durum"].get(sa, {}).get("UZUN_MOLA", 0) for sa in saatler]

    # Uyarı zamanları HTML
    if s["uyari_zamanlari"]:
        uyari_html = " ".join(
            f'<span style="background:#fef3f2;color:#a32d2d;border:1px solid #f7c1c1;'
            f'padding:3px 10px;border-radius:20px;font-size:13px">{z}</span>'
            for z in s["uyari_zamanlari"]
        )
    else:
        uyari_html = '<span style="color:#888">Uyarı yok — harika!</span>'

    # Odak skoru rengi
    if s["odak_skoru"] >= 80:
        skor_renk = "#1D9E75"
    elif s["odak_skoru"] >= 60:
        skor_renk = "#EF9F27"
    else:
        skor_renk = "#E24B4A"

    return f"""<!DOCTYPE html>
<html lang="tr">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>OfficeAssistant — {tarih}</title>
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js"></script>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
          background: #f4f4f0; color: #2c2c2a; min-height: 100vh; padding: 32px 24px; }}
  h1 {{ font-size: 22px; font-weight: 500; margin-bottom: 4px; }}
  .sub {{ color: #888; font-size: 14px; margin-bottom: 32px; }}

  .grid {{ display: grid; gap: 16px; }}
  .grid-2 {{ grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); }}
  .grid-4 {{ grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); margin-bottom: 16px; }}

  .card {{ background: #fff; border-radius: 12px; padding: 24px;
           border: 1px solid #e8e8e4; }}
  .card h2 {{ font-size: 13px; font-weight: 500; color: #888;
              text-transform: uppercase; letter-spacing: .05em; margin-bottom: 16px; }}

  .stat-val {{ font-size: 36px; font-weight: 500; line-height: 1; }}
  .stat-sub {{ font-size: 13px; color: #888; margin-top: 6px; }}

  .skor-ring {{ display: flex; flex-direction: column; align-items: center; gap: 8px; }}
  .skor-num {{ font-size: 52px; font-weight: 500; color: {skor_renk}; }}
  .skor-label {{ font-size: 13px; color: #888; }}

  .uyari-list {{ display: flex; flex-wrap: wrap; gap: 8px; }}

  canvas {{ max-height: 220px; }}

  @media (prefers-color-scheme: dark) {{
    body {{ background: #1a1a18; color: #d4d2c8; }}
    .card {{ background: #242422; border-color: #3a3a38; }}
    .card h2 {{ color: #666; }}
    .stat-sub {{ color: #666; }}
    .skor-label {{ color: #666; }}
  }}
</style>
</head>
<body>

<h1>OfficeAssistant</h1>
<p class="sub">{tarih} &nbsp;·&nbsp; {s["baslangic"]} – {s["bitis"]} &nbsp;·&nbsp; {s["toplam_kayit"]} kayıt</p>

<!-- Özet kartlar -->
<div class="grid grid-4">
  <div class="card">
    <h2>Toplam Süre</h2>
    <div class="stat-val">{dk_fmt(s["toplam_sure_dk"] * 60)}</div>
    <div class="stat-sub">{s["baslangic"]} – {s["bitis"]}</div>
  </div>
  <div class="card">
    <h2>Çalışma</h2>
    <div class="stat-val" style="color:#1D9E75">{dk_fmt(s["calisma_sn"])}</div>
    <div class="stat-sub">Dik oturuş, ekranda</div>
  </div>
  <div class="card">
    <h2>Mola</h2>
    <div class="stat-val" style="color:#378ADD">{dk_fmt(s["mola_sn"])}</div>
    <div class="stat-sub">Ekrandan uzak</div>
  </div>
  <div class="card">
    <h2>Postür Uyarısı</h2>
    <div class="stat-val" style="color:#E24B4A">{dk_fmt(s["uyari_sn"])}</div>
    <div class="stat-sub">Ortalama açı: {s["postur_aci_ort"]}°</div>
  </div>
</div>

<!-- Odak skoru + Pasta grafik -->
<div class="grid grid-2" style="margin-bottom:16px">
  <div class="card" style="display:flex;align-items:center;justify-content:center">
    <div class="skor-ring">
      <div class="skor-num">{s["odak_skoru"]}</div>
      <div class="skor-label">Odak Skoru (0–100)</div>
      <div class="stat-sub" style="text-align:center;margin-top:8px">
        Dik + ekranda geçen süre / toplam aktif süre
      </div>
    </div>
  </div>
  <div class="card">
    <h2>Zaman Dağılımı</h2>
    <canvas id="pieChart"></canvas>
  </div>
</div>

<!-- Saatlik yoğunluk -->
<div class="card" style="margin-bottom:16px">
  <h2>Saatlik Verimlilik</h2>
  <canvas id="barChart"></canvas>
</div>

<!-- Uyarı zamanları -->
<div class="card">
  <h2>Postür Uyarıları</h2>
  <div class="uyari-list">{uyari_html}</div>
</div>

<script>
const isDark = window.matchMedia('(prefers-color-scheme: dark)').matches;
const gridColor = isDark ? 'rgba(255,255,255,0.06)' : 'rgba(0,0,0,0.06)';
const tickColor = isDark ? '#666' : '#aaa';

// Pasta grafik
new Chart(document.getElementById('pieChart'), {{
  type: 'doughnut',
  data: {{
    labels: {pie_labels},
    datasets: [{{ data: {pie_values}, backgroundColor: {pie_colors},
                 borderWidth: 0, hoverOffset: 6 }}]
  }},
  options: {{
    responsive: true, maintainAspectRatio: true,
    plugins: {{
      legend: {{ position: 'bottom', labels: {{ color: tickColor, padding: 16, font: {{ size: 12 }} }} }}
    }}
  }}
}});

// Saatlik çubuk grafik
new Chart(document.getElementById('barChart'), {{
  type: 'bar',
  data: {{
    labels: {[f"{sa}:00" for sa in saatler]},
    datasets: [
      {{ label: 'Çalışma', data: {saat_calisma}, backgroundColor: '#1D9E75', borderRadius: 4 }},
      {{ label: 'Dikkat/Uyarı', data: {saat_dikkat}, backgroundColor: '#EF9F27', borderRadius: 4 }},
      {{ label: 'Mola', data: {saat_mola}, backgroundColor: '#378ADD', borderRadius: 4 }},
    ]
  }},
  options: {{
    responsive: true, maintainAspectRatio: true,
    scales: {{
      x: {{ stacked: true, grid: {{ color: gridColor }}, ticks: {{ color: tickColor }} }},
      y: {{ stacked: true, grid: {{ color: gridColor }}, ticks: {{ color: tickColor,
             callback: v => v < 60 ? v+'s' : Math.round(v/60)+'dk' }} }}
    }},
    plugins: {{
      legend: {{ labels: {{ color: tickColor, font: {{ size: 12 }} }} }}
    }}
  }}
}});
</script>
</body>
</html>"""


# ── Ana Akış ─────────────────────────────────────────────────────────────────

def main():
    # --list argümanı
    if "--list" in sys.argv:
        logs = list_logs()
        if not logs:
            print("Hiç log dosyası yok.")
        else:
            print("Mevcut log dosyaları:")
            for f in logs:
                print(f"  {f}")
        return

    # Tarih argümanı
    if len(sys.argv) > 1 and not sys.argv[1].startswith("--"):
        tarih = sys.argv[1]
    else:
        tarih = datetime.now().strftime("%Y-%m-%d")

    # CSV yükle
    try:
        filepath = find_log_file(tarih)
    except FileNotFoundError as e:
        print(f"HATA: {e}")
        print("İpucu: python dashboard/report.py --list")
        sys.exit(1)

    print(f"Log dosyası: {filepath}")
    rows = load_csv(filepath)

    if not rows:
        print("HATA: Log dosyası boş veya okunamadı.")
        sys.exit(1)

    print(f"{len(rows)} kayıt yüklendi.")

    # İstatistikleri hesapla
    stats = compute_stats(rows)

    # HTML oluştur
    html = render_html(stats, tarih)

    # Kaydet
    cikti_yolu = str(PROJECT_ROOT / "logs" / f"report_{tarih}.html")
    with open(cikti_yolu, "w", encoding="utf-8") as f:
        f.write(html)

    print(f"Rapor oluşturuldu: {cikti_yolu}")

    webbrowser.open(Path(cikti_yolu).as_uri())


if __name__ == "__main__":
    main()