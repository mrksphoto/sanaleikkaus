"""Vie Resolven litteraatit (sanatason aikakoodit ja puhujat) raakatiedostoksi.

Ennen ajoa: litteroi klipit Resolvessa (media pool > oikea klikkaus > Audio Transcription > Transcribe).
Ajo: Workspace > Console > Py3 (liitä tämä), tai Clauden Resolve-yhteyden kautta.
Tulos annetaan tyokalut/tuo_litteraatti.py:lle, joka tekee siitä maalaussivun projektin.
"""
import json
BIN = "Copart"            # media poolin kansio (juuritason alla)
KLIPIT = []               # tiedostonimen osia, esim. ["C262", "C277"]; tyhjä = kaikki litteroidut klipit
ULOS = "/tmp/raaka_litteraatti.json"

project = resolve.GetProjectManager().GetCurrentProject()
kansio = [f for f in project.GetMediaPool().GetRootFolder().GetSubFolderList() if f.GetName() == BIN][0]
klipit = []
for c in kansio.GetClipList():
    if KLIPIT and not any(k in c.GetName() for k in KLIPIT): continue
    if not c.GetClipProperty("File Path"): continue           # aikajanat yms. pois
    t = c.GetTranscription()
    if not t or not t.get("segments"): continue
    klipit.append({"name": c.GetName(), "path": c.GetClipProperty("File Path"), "fps": c.GetClipProperty("FPS"),
                   "start_tc": c.GetClipProperty("Start TC"), "frames": c.GetClipProperty("Frames"), "transcription": t})
json.dump({"project": project.GetName(), "bin": BIN, "clips": klipit}, open(ULOS, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(len(klipit), "klippiä ->", ULOS)
