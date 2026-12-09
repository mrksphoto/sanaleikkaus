#!/usr/bin/env python3
"""Tekstitys (.srt) leikkauksesta.

Lukee projektin data.json:n (sanatason litteraatti) ja leikkauksen segmentit
ja kirjoittaa .srt-tiedoston, joka seuraa leikkausta: pois leikatut sanat eivät näy.

Segmentit voi antaa kahdella tavalla:
  * maalaussivun "Tallenna leikkaus.json" (segmentit peräkkäin, alkaen 0:sta)
  * Resolvesta viety aikajanan puheraita (resolve/vie_segmentit.py), jossa on
    tl_in/tl_out: tämä vastaa aikajanaa myös käsin tehtyjen muutosten jälkeen.

Käyttö:
  python3 tekstitys.py data.json leikkaus.json ulos.srt [--puhujat I,T] [--korjaukset korjaukset.json]

korjaukset.json: {"Jönköping": "Jonköping", "24 senttinen": "24-senttinen"} (korvataan lopullisesta tekstistä)
"""
import json, re, argparse

MAX_CUE = 84      # merkkiä / repliikki
MAX_LINE = 42     # merkkiä / rivi
MAX_SECS = 7      # repliikin enimmäiskesto

def load_segments(seg, fps):
    segs = seg["segments"] if isinstance(seg, dict) else seg
    out, t = [], 0
    for s in segs:
        n = s["src_out"] - s["src_in"]
        tl_in = s.get("tl_in", t)
        out.append((s["clip"], tl_in, s.get("tl_out", tl_in + n), s["src_in"], s["src_in"] + n))
        t = tl_in + n
    return out

def words_on_timeline(data, segs, speakers):
    words = []
    for clip, t0, t1, s0, s1 in segs:
        ws = [w for it in data["items"] if it["k"] == clip and (not speakers or it["sp"] in speakers)
              for w in it["w"] if s0 - 3 <= w[1] < s1 - 2]
        for w, a, b in sorted(ws, key=lambda x: x[1]):
            ta = max(t0, t0 + (a - s0)); tb = min(t1, t0 + (b - s0))
            words.append([w, ta, max(tb, ta + 3), t1])
    return words

def length(ws): return len(" ".join(x[0] for x in ws))

def make_cues(words, fps):
    sents, cur = [], []
    for w in words:
        if cur and w[1] - cur[-1][2] > 0.6 * fps: sents.append(cur); cur = []
        cur.append(w)
        if w[0][-1] in ".?!": sents.append(cur); cur = []
    if cur: sents.append(cur)
    cues = []
    for se in sents:
        if length(se) <= MAX_CUE and se[-1][2] - se[0][1] <= MAX_SECS * fps:
            cues.append(se); continue
        n = max(2, -(-length(se) // 80)); target = length(se) / n; chunk = []
        for k, w in enumerate(se):
            chunk.append(w); rest = se[k + 1:]
            if not rest: break
            l = length(chunk)
            if (l >= target * 0.85 and (w[0].endswith(",") or l >= target)) or l + 1 + len(rest[0][0]) > 80:
                if length(rest) < 14 and l + length(rest) <= 90: continue
                cues.append(chunk); chunk = []
        if chunk: cues.append(chunk)
    return cues

def wrap(t):
    if len(t) <= MAX_LINE: return t
    best = None
    for m in re.finditer(" ", t):
        a, b = t[:m.start()], t[m.start() + 1:]
        score = abs(len(a) - len(b)) - (8 if a.endswith(",") else 0)
        if max(len(a), len(b)) <= MAX_LINE + 2 and (best is None or score < best[0]): best = (score, a, b)
    if best: return best[1] + "\n" + best[2]
    sp = [m.start() for m in re.finditer(" ", t)]; k = min(sp, key=lambda x: abs(x - len(t) / 2))
    return t[:k] + "\n" + t[k + 1:]

def tc(f, fps):
    ms = round(f * 1000 / fps); h, ms = divmod(ms, 3600000); m, ms = divmod(ms, 60000); s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"

def build(data, seg, speakers=None, fixes=None):
    fps = data.get("fps", 25)
    cues = make_cues(words_on_timeline(data, load_segments(seg, fps), speakers), fps)
    out, prev_end = [], 0
    for n, c in enumerate(cues, 1):
        a = max(c[0][1], prev_end); b = c[-1][2] + round(0.24 * fps)
        nxt = cues[n][0][1] if n < len(cues) else 10 ** 9
        b = min(b, nxt - 1, c[-1][3])
        if b - a < fps and nxt - 1 - a >= fps: b = a + fps
        t = " ".join(x[0] for x in c)
        if n == 1 or cues[n - 2][-1][0][-1] in ".?!": t = t[0].upper() + t[1:]
        for k, v in (fixes or {}).items(): t = t.replace(k, v)
        out.append(f"{n}\n{tc(a, fps)} --> {tc(b, fps)}\n{wrap(t)}\n"); prev_end = b
    return "\n".join(out)

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("data"); ap.add_argument("segmentit"); ap.add_argument("ulos")
    ap.add_argument("--puhujat", help="pilkuilla erotetut puhujakoodit, jotka tekstitetään (oletus: kaikki)")
    ap.add_argument("--korjaukset", help="JSON-tiedosto: {väärä: oikea}")
    a = ap.parse_args()
    srt = build(json.load(open(a.data, encoding="utf-8")), json.load(open(a.segmentit, encoding="utf-8")),
                set(a.puhujat.split(",")) if a.puhujat else None,
                json.load(open(a.korjaukset, encoding="utf-8")) if a.korjaukset else None)
    open(a.ulos, "w", encoding="utf-8").write(srt)
    print(f"{srt.count('-->')} repliikkiä -> {a.ulos}")
