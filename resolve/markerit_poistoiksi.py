"""Lue aikajanan markeriparit poistoväleiksi (tiivista_srt.py:n --poistot).

Markerit luetaan järjestyksessä pareina: 1.–2., 3.–4. jne. Tulostaa välit muodossa 388-405,421-433.
Itse leikkaus (puhe + kuvituksen lyhennys) tehdään toistaiseksi Clauden kautta.
"""
tl = resolve.GetProjectManager().GetCurrentProject().GetCurrentTimeline()
m = sorted(int(k) for k in tl.GetMarkers())
print(",".join(f"{m[i]}-{m[i+1]}" for i in range(0, len(m) - 1, 2)))
