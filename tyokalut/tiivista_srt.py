#!/usr/bin/env python3
"""Ajasta .srt uudelleen, kun aikajanalta on poistettu välejä (taukojen tiivistys).

Käyttö:
  python3 tiivista_srt.py sisaan.srt ulos.srt --poistot 388-405,421-433 [--fps 25]

Poistot ovat ruutuvälejä vanhalla aikajanalla (alku-loppu, loppu ei sisälly),
esim. Resolven markeriparit. Tekstit eivät muutu, vain ajat.
"""
import argparse

def mapper(cuts):
    cuts = sorted(cuts)
    def m(t):
        s = 0
        for a, b in cuts:
            if t >= b: s += b - a
            elif t > a: s += t - a
        return t - s
    return m

def to_f(s, fps):
    h, m, r = s.split(":"); sec, ms = r.split(",")
    return round((int(h) * 3600 + int(m) * 60 + int(sec) + int(ms) / 1000) * fps)

def to_tc(f, fps):
    ms = round(f * 1000 / fps); h, ms = divmod(ms, 3600000); m, ms = divmod(ms, 60000); s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"

def retime(text, cuts, fps=25):
    m = mapper(cuts); out = []
    for i, c in enumerate(text.strip().split("\n\n"), 1):
        _, t, body = c.split("\n", 2); a, b = t.split(" --> ")
        out.append(f"{i}\n{to_tc(m(to_f(a, fps)), fps)} --> {to_tc(m(to_f(b, fps)), fps)}\n{body}")
    return "\n\n".join(out) + "\n"

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("sisaan"); ap.add_argument("ulos"); ap.add_argument("--poistot", required=True); ap.add_argument("--fps", type=int, default=25)
    a = ap.parse_args()
    cuts = [tuple(int(x) for x in p.split("-")) for p in a.poistot.split(",")]
    open(a.ulos, "w", encoding="utf-8").write(retime(open(a.sisaan, encoding="utf-8").read(), cuts, a.fps))
    print(f"poistettu {sum(b - a for a, b in cuts)} ruutua -> {a.ulos}")
