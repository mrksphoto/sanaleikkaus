"""Rakenna maalaussivun leikkauksesta (leikkaus.json) puheraita uudelle aikajanalle.

Ajo: Resolvessa Workspace > Console > Py3, tai Clauden Resolve-yhteyden kautta.
Olettaa, että lähdeklipit ovat samalla kuvataajuudella kuin aikajana (src-ruudut = lähteen ruutuja).
"""
import json
LEIKKAUS = "/polku/Projekti_leikkaus.json"
BIN = "Copart"                               # media poolin kansio, josta klipit haetaan
KLIPIT = {"C262": "C262", "C277": "C277"}    # data.json:n klippikoodi -> tiedostonimen osa
NIMI = "Puheleikkaus"

project = resolve.GetProjectManager().GetCurrentProject()
mp = project.GetMediaPool()
kansio = [f for f in mp.GetRootFolder().GetSubFolderList() if f.GetName() == BIN][0]
media = {k: next(c for c in kansio.GetClipList() if osa in c.GetName()) for k, osa in KLIPIT.items()}
tl = mp.CreateEmptyTimeline(NIMI); project.SetCurrentTimeline(tl); s0 = tl.GetStartFrame()
rec = 0
for s in json.load(open(LEIKKAUS))["segments"]:
    m = media[s["clip"]]; n = s["src_out"] - s["src_in"]
    kuva = mp.AppendToTimeline([{"mediaPoolItem": m, "startFrame": s["src_in"], "endFrame": s["src_out"],
                                 "mediaType": 1, "trackIndex": 1, "recordFrame": s0 + rec}]) or []
    aani = mp.AppendToTimeline([{"mediaPoolItem": m, "startFrame": s["src_in"], "endFrame": s["src_out"],
                                 "mediaType": 2, "trackIndex": 1, "recordFrame": s0 + rec}]) or []
    if kuva and aani: tl.SetClipsLinked([i for i in kuva + aani if i], True)
    rec += n
print("valmis:", rec, "ruutua")
