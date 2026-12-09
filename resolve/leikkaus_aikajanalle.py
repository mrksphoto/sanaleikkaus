"""Rakenna Sanaleikkauksen leikkauksesta puheraita uudelle aikajanalle.

LEIKKAUS voi olla
  * hallintanäkymän "Kopioi Resolve-linkki" -osoite (https://...api.php?...a=leikkaus...)
  * tai sivulta tallennettu leikkaus.json-tiedoston polku.
Ajo: Resolvessa Workspace > Console > Py3 (liitä tämä), tai Clauden Resolve-yhteyden kautta.
Klipit haetaan koko media poolista tiedostonimen perusteella. Olettaa, että lähdeklipit ovat
samalla kuvataajuudella kuin aikajana.
"""
import json, subprocess
LEIKKAUS = "https://..."        # linkki tai tiedostopolku
NIMI = ""                       # aikajanan nimi; tyhjä = projektin nimi + tekijä

def lue(src):
    if src.startswith("http"):
        try:
            import urllib.request
            return json.load(urllib.request.urlopen(src, timeout=20))
        except Exception:
            return json.loads(subprocess.run(["curl", "-fsSL", src], capture_output=True, check=True).stdout)
    return json.load(open(src, encoding="utf-8"))

def kaikki_klipit(kansio):
    for c in kansio.GetClipList(): yield c
    for k in kansio.GetSubFolderList(): yield from kaikki_klipit(k)

d = lue(LEIKKAUS)
project = resolve.GetProjectManager().GetCurrentProject()
mp = project.GetMediaPool()
pool = [c for c in kaikki_klipit(mp.GetRootFolder()) if c.GetClipProperty("File Path")]
def media(seg):
    for c in pool:
        if seg.get("file") and c.GetName() == seg["file"]: return c
    for c in pool:
        if seg["clip"] in c.GetName(): return c
    raise RuntimeError("Klippiä ei löydy media poolista: " + (seg.get("file") or seg["clip"]))

nimi = NIMI or " ".join(x for x in [d.get("name", "Sanaleikkaus"), "leikkaus", d.get("who", "")] if x)
kaytetyt = {project.GetTimelineByIndex(i + 1).GetName() for i in range(project.GetTimelineCount())}
n, uusi = 2, nimi
while uusi in kaytetyt: uusi = f"{nimi} {n}"; n += 1
tl = mp.CreateEmptyTimeline(uusi); project.SetCurrentTimeline(tl); s0 = tl.GetStartFrame()
rec = 0
for s in d["segments"]:
    m = media(s)
    kuva = mp.AppendToTimeline([{"mediaPoolItem": m, "startFrame": s["src_in"], "endFrame": s["src_out"],
                                 "mediaType": 1, "trackIndex": 1, "recordFrame": s0 + rec}]) or []
    aani = mp.AppendToTimeline([{"mediaPoolItem": m, "startFrame": s["src_in"], "endFrame": s["src_out"],
                                 "mediaType": 2, "trackIndex": 1, "recordFrame": s0 + rec}]) or []
    osat = [i for i in kuva + aani if i]
    if len(osat) > 1: tl.SetClipsLinked(osat, True)
    rec += s["src_out"] - s["src_in"]
print(f"{uusi}: {len(d['segments'])} pätkää, {rec} ruutua")
