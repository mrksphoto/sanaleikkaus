"""Vie nykyisen aikajanan puheraita segmenteiksi (tekstitys.py:n syöte).

Ajo: Resolvessa Workspace > Console > Py3, tai Clauden Resolve-yhteyden kautta.
Muuta RAITA ja ULOS tarpeen mukaan. KLIPIT kertoo, mikä data.json:n klippikoodi
vastaa mitäkin mediatiedostoa (tiedostonimen osa -> koodi).
"""
import json
RAITA = 1
ULOS = "/tmp/segmentit.json"
KLIPIT = {"C262": "C262", "C277": "C277"}   # tiedostonimen osa -> data.json:n klippikoodi

project = resolve.GetProjectManager().GetCurrentProject()
tl = project.GetCurrentTimeline(); s0 = tl.GetStartFrame()
segs = []
for it in tl.GetItemListInTrack("video", RAITA):
    koodi = next((v for k, v in KLIPIT.items() if k in it.GetName()), None)
    if not koodi: continue
    a, b, o = it.GetStart() - s0, it.GetEnd() - s0, it.GetLeftOffset()
    segs.append({"clip": koodi, "tl_in": a, "tl_out": b, "src_in": o, "src_out": o + (b - a)})
json.dump({"segments": segs}, open(ULOS, "w"), indent=1)
print(len(segs), "segmenttiä ->", ULOS)
