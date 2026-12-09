#!/usr/bin/env python3
"""Julkaise projekti jaettavaksi linkillä (toimittajalle / ohjaajalle).

Tekee kansion julkaisu/, joka vastaa palvelimen sanaleikkaus-kansiota:
  julkaisu/index.html, julkaisu/api.php           (sivu ja tallennusrajapinta)
  julkaisu/p/<tunniste>/data.json, audio.mp3      (projekti)
  julkaisu/p/<tunniste>/avain.php                 (hallinta-avain, ei näy selaimelle)
Siirrä julkaisu-kansion sisältö palvelimelle (esim. Cyberduck) ja lähetä tulostuva linkki.

Käyttö:
  python3 julkaise.py projektit/Copart --osoite https://arkistoikuvasi.fi/sanaleikkaus [--ulos julkaisu]
"""
import argparse, json, os, re, secrets, shutil

def slug(s):
    s = s.lower().translate(str.maketrans("äöå", "aoa"))
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")[:30] or "projekti"

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("projekti"); ap.add_argument("--osoite", required=True); ap.add_argument("--ulos", default="julkaisu")
    a = ap.parse_args()
    here = os.path.dirname(os.path.abspath(__file__)); web = os.path.join(here, "..", "web")
    data = json.load(open(os.path.join(a.projekti, "data.json"), encoding="utf-8"))
    pid = f"{slug(data.get('name', 'projekti'))}-{secrets.token_hex(5)}"
    key = secrets.token_urlsafe(18)
    dest = os.path.join(a.ulos, "p", pid); os.makedirs(dest)
    for f in ("index.html", "api.php"): shutil.copy(os.path.join(web, f), os.path.join(a.ulos, f))
    shutil.copy(os.path.join(a.projekti, "data.json"), dest)
    audio = os.path.join(a.projekti, "audio.mp3")
    if os.path.exists(audio): shutil.copy(audio, dest)
    else: print("Huom: audio.mp3 puuttuu projektista")
    open(os.path.join(dest, "avain.php"), "w").write("<?php return " + json.dumps(key) + ";\n")
    base = a.osoite.rstrip("/")
    links = {"projekti": pid, "toimittajalle": f"{base}/?p={pid}", "hallinta": f"{base}/?p={pid}&admin={key}"}
    ldir = a.ulos.rstrip("/") + "_linkit"; os.makedirs(ldir, exist_ok=True)   # ei palvelimelle: sisältää hallinta-avaimen
    json.dump(links, open(os.path.join(ldir, pid + ".json"), "w"), indent=1)
    print(f"Siirrä kansion '{a.ulos}' sisältö osoitteeseen {base}/")
    print(f"Linkit tallessa: {ldir}/{pid}.json (älä siirrä palvelimelle)\n")
    print("Toimittajalle:", links["toimittajalle"]); print("Hallinta:     ", links["hallinta"])
