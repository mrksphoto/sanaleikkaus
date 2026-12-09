#!/usr/bin/env python3
"""Tee maalaussivun projekti (data.json + audio.mp3) Resolven litteraatista.

Syöte: resolve/vie_litteraatti.py:n tuottama raaka_litteraatti.json.

Käyttö:
  python3 tuo_litteraatti.py raaka_litteraatti.json projektit/Nimi [--nimi Nimi] [--ei-aanta]
                             [--polku "/Volumes/Levy=/toinen/polku"]

- Lauseet katkaistaan pisteestä, kysymys- ja huutomerkistä, puhujan vaihtuessa ja yli 1,5 s tauosta.
- Ääni: klippien äänet peräkkäin yhteen mp3:een (mono). Vaatii ffmpegin; --ei-aanta ohittaa.
- Klippikoodi poimitaan tiedostonimestä (esim. C262), muuten K1, K2...
"""
import json, re, os, sys, argparse, subprocess, shutil

COLORS = ["#2f6fb0", "#b07a1a", "#1f9a72", "#a8437f", "#6b5fc7", "#8a8a8a"]
GAP_S = 1.5

def tc2f(tc, fps):
    h, m, s, f = (int(x) for x in re.split("[:;]", tc))
    return (h * 3600 + m * 60 + s) * fps + f

def clip_code(name, n, used):
    m = re.search(r"C\d{3,4}", name)
    code = m.group(0) if m else f"K{n}"
    while code in used: code += "b"
    return code

def convert(raw, name=None):
    clips, items, speakers, offset = {}, [], {}, 0.0
    fpss = {round(float(c["fps"])) for c in raw["clips"]}
    if len(fpss) > 1: print("Varoitus: klipeillä eri kuvataajuuksia", sorted(fpss), "- käytetään ensimmäisen klipin taajuutta", file=sys.stderr)
    fps = round(float(raw["clips"][0]["fps"]))
    for n, c in enumerate(raw["clips"], 1):
        cf = round(float(c["fps"])); start = tc2f(c["start_tc"], cf)
        code = clip_code(c["name"], n, clips)
        clips[code] = {"label": os.path.splitext(c["name"])[0], "file": c["name"], "start": start, "o": round(offset, 3)}
        cur, cur_sp = [], None
        def flush():
            nonlocal cur
            if cur: items.append({"id": f"{code}-{cur[0][1]}", "k": code, "sp": cur_sp, "w": cur})
            cur = []
        for seg in c["transcription"]["segments"]:
            sp_name = seg.get("speaker") or "Puhuja"
            if sp_name not in speakers:
                k = chr(ord("A") + len(speakers))
                speakers[sp_name] = {"code": k, "n": sp_name, "c": COLORS[len(speakers) % len(COLORS)]}
            sp = speakers[sp_name]["code"]
            for w in seg.get("words", []):
                text = w["text"].strip()
                if not text or text == "(...)": continue
                a, b = tc2f(w["start"], cf) - start, tc2f(w["end"], cf) - start
                if cur and (sp != cur_sp or a - cur[-1][2] > GAP_S * cf): flush()
                cur_sp = sp; cur.append([text, a, max(b, a + 1)])
                if text[-1] in ".?!": flush()
        flush()
        offset += int(c["frames"]) / cf
    name = name or raw.get("bin") or raw.get("project") or "Projekti"
    return {"title": f"{name} – litteraatin maalaus", "name": name, "fps": fps,
            "speakers": {v["code"]: {"n": v["n"], "c": v["c"]} for v in speakers.values()},
            "clips": clips, "items": items, "presets": {}}

def make_audio(raw, out, remap):
    if not shutil.which("ffmpeg"): print("ffmpeg puuttuu: ääntä ei tehty. Vie ääni käsin tiedostoksi audio.mp3.", file=sys.stderr); return False
    paths = []
    for c in raw["clips"]:
        p = c["path"]
        for a, b in remap: p = p.replace(a, b)
        if not os.path.exists(p): print("Lähdetiedostoa ei löydy:", p, file=sys.stderr); return False
        paths.append(p)
    cmd = ["ffmpeg", "-v", "error", "-y"]
    for p in paths: cmd += ["-i", p]
    flt = "".join(f"[{i}:a]aresample=48000,pan=mono|c0=0.5*c0+0.5*c1[a{i}];" for i in range(len(paths)))
    flt += "".join(f"[a{i}]" for i in range(len(paths))) + f"concat=n={len(paths)}:v=0:a=1[o]"
    cmd += ["-filter_complex", flt, "-map", "[o]", "-b:a", "64k", out]
    return subprocess.run(cmd).returncode == 0

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("raaka"); ap.add_argument("kansio"); ap.add_argument("--nimi"); ap.add_argument("--ei-aanta", action="store_true")
    ap.add_argument("--polku", action="append", default=[], help="VANHA=UUSI, korvaa lähdepolun alun (voi toistaa)")
    a = ap.parse_args()
    raw = json.load(open(a.raaka, encoding="utf-8")); os.makedirs(a.kansio, exist_ok=True)
    d = convert(raw, a.nimi)
    json.dump(d, open(os.path.join(a.kansio, "data.json"), "w", encoding="utf-8"), ensure_ascii=False)
    print(f"{len(d['clips'])} klippiä, {len(d['items'])} lausetta, puhujat: " + ", ".join(f"{k}={v['n']}" for k, v in d["speakers"].items()))
    if not a.ei_aanta and make_audio(raw, os.path.join(a.kansio, "audio.mp3"), [p.split("=", 1) for p in a.polku]):
        print("ääni ->", os.path.join(a.kansio, "audio.mp3"))
