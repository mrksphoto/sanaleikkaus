"""Sanaleikkaus: julkaise litteraatti jaettavaksi ja hae valmiit leikkaukset aikajanalle.

Asennus: kopioi tämä tiedosto kansioon
  ~/Library/Application Support/Blackmagic Design/DaVinci Resolve/Fusion/Scripts/Utility/
ja aja Resolvessa valikosta Workspace > Scripts > Sanaleikkaus.
Palvelimella pitää olla Sanaleikkauksen index.html, api.php ja paaavain.php.
"""
import json, os, re, subprocess, tempfile, time

ASETUSKANSIO = os.path.expanduser("~/Library/Application Support/Sanaleikkaus")
ASETUKSET = os.path.join(ASETUSKANSIO, "asetukset.json")
REKISTERI = os.path.join(ASETUSKANSIO, "projektit.json")
COLORS = ["#2f6fb0", "#b07a1a", "#1f9a72", "#a8437f", "#6b5fc7", "#8a8a8a"]
PALA = 4 * 1024 * 1024

# ---------- asetukset ja verkko ----------
def lue_json(polku, oletus):
    try: return json.load(open(polku, encoding="utf-8"))
    except Exception: return oletus

def kirjoita_json(polku, data):
    os.makedirs(os.path.dirname(polku), exist_ok=True)
    json.dump(data, open(polku, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    try: os.chmod(polku, 0o600)
    except Exception: pass

def http(url, data=None, headers=None, tiedosto=None):
    """Pyyntö curlilla (käyttää järjestelmän varmenteita). Palauttaa (tila, json|None)."""
    cmd = ["curl", "-sS", "--max-time", "300", "-w", "\n%{http_code}"]
    for k, v in (headers or {}).items(): cmd += ["-H", f"{k}: {v}"]
    tmp = None
    if data is not None:
        tmp = tempfile.NamedTemporaryFile(delete=False); tmp.write(data); tmp.close(); tiedosto = tmp.name
    if tiedosto: cmd += ["-X", "POST", "-H", "Content-Type: application/octet-stream", "--data-binary", "@" + tiedosto]
    try:
        r = subprocess.run(cmd + [url], capture_output=True)
    finally:
        if tmp: os.unlink(tmp.name)
    if r.returncode != 0: raise RuntimeError("Yhteys ei onnistu: " + r.stderr.decode(errors="replace").strip())
    body, _, code = r.stdout.decode("utf-8", errors="replace").rpartition("\n")
    try: j = json.loads(body)
    except Exception: j = None
    return int(code or 0), j

# ---------- litteraatti -> data.json ----------
def tc2f(tc, fps):
    h, m, s, f = (int(x) for x in re.split("[:;]", tc))
    return (h * 3600 + m * 60 + s) * fps + f

def muunna(raw, nimi):
    clips, items, speakers, offset, GAP = {}, [], {}, 0.0, 1.5
    fps = round(float(raw["clips"][0]["fps"]))
    for n, c in enumerate(raw["clips"], 1):
        cf = round(float(c["fps"])); start = tc2f(c["start_tc"], cf)
        m = re.search(r"C\d{3,4}", c["name"]); code = m.group(0) if m else f"K{n}"
        while code in clips: code += "b"
        clips[code] = {"label": os.path.splitext(c["name"])[0], "file": c["name"], "start": start, "o": round(offset, 3)}
        cur, cur_sp = [], None
        for seg in c["transcription"]["segments"]:
            sp_name = seg.get("speaker") or "Puhuja"
            if sp_name not in speakers:
                speakers[sp_name] = {"code": chr(ord("A") + len(speakers)), "n": sp_name, "c": COLORS[len(speakers) % len(COLORS)]}
            sp = speakers[sp_name]["code"]
            for w in seg.get("words", []):
                text = w["text"].strip()
                if not text or text == "(...)": continue
                a, b = tc2f(w["start"], cf) - start, tc2f(w["end"], cf) - start
                if cur and (sp != cur_sp or a - cur[-1][2] > GAP * cf):
                    items.append({"id": f"{code}-{cur[0][1]}", "k": code, "sp": cur_sp, "w": cur}); cur = []
                cur_sp = sp; cur.append([text, a, max(b, a + 1)])
                if text[-1] in ".?!":
                    items.append({"id": f"{code}-{cur[0][1]}", "k": code, "sp": cur_sp, "w": cur}); cur = []
        if cur: items.append({"id": f"{code}-{cur[0][1]}", "k": code, "sp": cur_sp, "w": cur})
        offset += int(c["frames"]) / cf
    return {"title": f"{nimi} – litteraatin maalaus", "name": nimi, "fps": fps,
            "speakers": {v["code"]: {"n": v["n"], "c": v["c"]} for v in speakers.values()},
            "clips": clips, "items": items, "presets": {}}

# ---------- Resolve ----------
def kansiot(juuri, polku=""):
    out = []
    for k in juuri.GetSubFolderList():
        p = polku + k.GetName(); out.append((p, k)); out += kansiot(k, p + " / ")
    return out

def kaikki_klipit(kansio):
    for c in kansio.GetClipList(): yield c
    for k in kansio.GetSubFolderList(): yield from kaikki_klipit(k)

def litteroidut(kansio):
    """Kansion mediaklipit (ei alikansiot): (litteroidut raakadatana, litteroimattomien nimet)."""
    ok, puuttuu = [], []
    for c in kansio.GetClipList():
        if not c.GetClipProperty("File Path") or "Audio" not in (c.GetClipProperty("Type") or "Audio"): continue
        t = c.GetTranscription()
        if t and t.get("segments"):
            ok.append({"name": c.GetName(), "path": c.GetClipProperty("File Path"), "fps": c.GetClipProperty("FPS"),
                       "start_tc": c.GetClipProperty("Start TC"), "frames": c.GetClipProperty("Frames"), "transcription": t, "_item": c})
        else: puuttuu.append(c.GetName())
    return ok, puuttuu

def renderoi_aani(resolve, project, klipit, tila=lambda t: None):
    """Klippien äänet peräkkäin yhdeksi tiedostoksi (m4a, tai mp4 jos afconvert puuttuu). Palauttaa (polku, pääte)."""
    mp = project.GetMediaPool(); ennen_tl = project.GetCurrentTimeline(); ennen_sivu = resolve.GetCurrentPage()
    tmp = tempfile.mkdtemp(prefix="sanaleikkaus_")
    tl = mp.CreateEmptyTimeline("_sanaleikkaus_aani_%d" % int(time.time()))
    job = None
    try:
        project.SetCurrentTimeline(tl); s0 = tl.GetStartFrame(); tlfps = float(tl.GetSetting("timelineFrameRate")); offset = 0.0
        for c in klipit:
            cf = round(float(c["fps"])); n = int(c["frames"])
            mp.AppendToTimeline([{"mediaPoolItem": c["_item"], "startFrame": 0, "endFrame": n, "mediaType": 2,
                                  "trackIndex": 1, "recordFrame": s0 + round(offset * tlfps)}])
            offset += n / cf
        resolve.OpenPage("deliver"); project.SetCurrentRenderMode(1)
        project.SetCurrentRenderFormatAndCodec("mp4", "H264")
        project.SetRenderSettings({"SelectAllFrames": True, "TargetDir": tmp, "CustomName": "aani", "ExportVideo": False, "ExportAudio": True, "ExportSubtitle": False})
        job = project.AddRenderJob(); project.StartRendering([job], False)
        t0 = time.time()
        while True:
            st = project.GetRenderJobStatus(job).get("JobStatus", "")
            if st in ("Complete", "Failed", "Cancelled"): break
            if time.time() - t0 > 900: project.StopRendering(); raise RuntimeError("Äänen renderöinti ei valmistunut (15 min).")
            tila("Renderöidään ääntä… %s %%" % project.GetRenderJobStatus(job).get("CompletionPercentage", 0)); time.sleep(1)
        if st != "Complete": raise RuntimeError("Äänen renderöinti epäonnistui: " + st)
    finally:
        if job: project.DeleteRenderJob(job)
        if ennen_tl: project.SetCurrentTimeline(ennen_tl)
        mp.DeleteTimelines([tl])
        if ennen_sivu: resolve.OpenPage(ennen_sivu)
    src = os.path.join(tmp, "aani.mp4")
    if not os.path.exists(src): raise RuntimeError("Äänitiedostoa ei syntynyt.")
    if os.path.exists("/usr/bin/afconvert"):
        dst = os.path.join(tmp, "audio.m4a")
        r = subprocess.run(["/usr/bin/afconvert", "-f", "m4af", "-d", "aac", "-b", "64000", src, dst], capture_output=True)
        if r.returncode == 0 and os.path.getsize(dst) > 1000: return dst, "m4a"
    return src, "mp4"

def julkaise(resolve, kansio, nimi, cfg, tila=lambda t: None):
    project = resolve.GetProjectManager().GetCurrentProject()
    klipit, puuttuu = litteroidut(kansio)
    if not klipit: raise RuntimeError("Kansiossa ei ole litteroituja klippejä. Litteroi ensin: oikea klikkaus > Audio Transcription > Transcribe.")
    data = muunna({"clips": klipit}, nimi)
    tila("Renderöidään ääntä…")
    polku, ext = renderoi_aani(resolve, project, klipit, tila)
    data["audio"] = "audio." + ext
    base = cfg["osoite"].rstrip("/")
    tila("Luodaan projekti palvelimelle…")
    code, j = http(base + "/api.php?a=create", data=json.dumps(data, ensure_ascii=False).encode("utf-8"), headers={"X-Paaavain": cfg["paaavain"]})
    if code != 200 or not j: raise RuntimeError("Projektin luonti ei onnistunut (%s %s). Tarkista osoite ja pääavain." % (code, (j or {}).get("virhe", "")))
    pid, admin = j["p"], j["admin"]
    koko = os.path.getsize(polku)
    with open(polku, "rb") as f:
        i = 0
        while True:
            pala = f.read(PALA)
            if not pala: break
            tila("Lähetetään ääntä… %d %%" % min(100, 100 * (i * PALA + len(pala)) // max(1, koko)))
            c2, j2 = http("%s/api.php?p=%s&a=audio&k=%s&ext=%s&part=%d" % (base, pid, admin, ext, i), data=pala)
            if c2 != 200: raise RuntimeError("Äänen lähetys ei onnistunut (%s)." % c2)
            i += 1
    rivi = {"p": pid, "admin": admin, "nimi": nimi, "resolve_projekti": project.GetName(), "luotu": time.strftime("%Y-%m-%d %H:%M"),
            "linkki": "%s/?p=%s" % (base, pid), "hallinta": "%s/?p=%s&admin=%s" % (base, pid, admin)}
    rek = lue_json(REKISTERI, []); rek.insert(0, rivi); kirjoita_json(REKISTERI, rek)
    rivi["litteroimatta"] = puuttuu
    return rivi

def hae_tallennukset(cfg, rivi):
    code, j = http("%s/api.php?p=%s&a=list&k=%s" % (cfg["osoite"].rstrip("/"), rivi["p"], rivi["admin"]))
    if code != 200 or not j: raise RuntimeError("Tallennusten haku ei onnistunut (%s)." % code)
    return j["saves"]

def rakenna_aikajana(resolve, cfg, rivi, tiedosto):
    code, d = http("%s/api.php?p=%s&a=leikkaus&k=%s&f=%s" % (cfg["osoite"].rstrip("/"), rivi["p"], rivi["admin"], tiedosto))
    if code != 200 or not d: raise RuntimeError("Leikkauksen haku ei onnistunut (%s)." % code)
    if not d["segments"]: raise RuntimeError("Leikkaus on tyhjä.")
    project = resolve.GetProjectManager().GetCurrentProject(); mp = project.GetMediaPool()
    pool = [c for c in kaikki_klipit(mp.GetRootFolder()) if c.GetClipProperty("File Path")]
    def media(seg):
        for c in pool:
            if seg.get("file") and c.GetName() == seg["file"]: return c
        for c in pool:
            if seg["clip"] in c.GetName(): return c
        raise RuntimeError("Klippiä ei löydy tästä Resolve-projektista: " + (seg.get("file") or seg["clip"]))
    for s in d["segments"]: media(s)                     # tarkista ennen kuin luodaan mitään
    nimi = " ".join(x for x in [d.get("name") or rivi["nimi"], "leikkaus", d.get("who", "")] if x)
    kaytetyt = {project.GetTimelineByIndex(i + 1).GetName() for i in range(project.GetTimelineCount())}
    n, uusi = 2, nimi
    while uusi in kaytetyt: uusi = "%s %d" % (nimi, n); n += 1
    tl = mp.CreateEmptyTimeline(uusi); project.SetCurrentTimeline(tl); s0 = tl.GetStartFrame(); rec = 0
    for s in d["segments"]:
        m = media(s); osat = []
        for mt in (1, 2):
            osat += [i for i in (mp.AppendToTimeline([{"mediaPoolItem": m, "startFrame": s["src_in"], "endFrame": s["src_out"],
                                                       "mediaType": mt, "trackIndex": 1, "recordFrame": s0 + rec}]) or []) if i]
        if len(osat) > 1: tl.SetClipsLinked(osat, True)
        rec += s["src_out"] - s["src_in"]
    return uusi, len(d["segments"]), rec

# ---------- ikkuna ----------
def ikkuna(resolve, bmd):
    fu = resolve.Fusion(); ui = fu.UIManager; disp = bmd.UIDispatcher(ui)
    cfg = lue_json(ASETUKSET, {"osoite": "", "paaavain": ""})
    project = resolve.GetProjectManager().GetCurrentProject(); mp = project.GetMediaPool()
    kans = kansiot(mp.GetRootFolder())
    win = disp.AddWindow({"ID": "SL", "WindowTitle": "Sanaleikkaus", "Geometry": [300, 200, 560, 620]}, ui.VGroup({"Spacing": 8}, [
        ui.Label({"Text": "<b>Palvelin</b>", "Weight": 0}),
        ui.HGroup({"Weight": 0}, [ui.Label({"Text": "Osoite", "Weight": 0, "MinimumSize": [70, 0]}), ui.LineEdit({"ID": "Osoite", "Text": cfg.get("osoite", ""), "PlaceholderText": "https://oma.palvelin/sanaleikkaus"})]),
        ui.HGroup({"Weight": 0}, [ui.Label({"Text": "Pääavain", "Weight": 0, "MinimumSize": [70, 0]}), ui.LineEdit({"ID": "Avain", "Text": cfg.get("paaavain", ""), "EchoMode": "Password"})]),
        ui.Label({"Text": "<b>1. Julkaise litteraatti</b>", "Weight": 0}),
        ui.HGroup({"Weight": 0}, [ui.Label({"Text": "Kansio", "Weight": 0, "MinimumSize": [70, 0]}), ui.ComboBox({"ID": "Kansio"})]),
        ui.HGroup({"Weight": 0}, [ui.Label({"Text": "Nimi", "Weight": 0, "MinimumSize": [70, 0]}), ui.LineEdit({"ID": "Nimi", "PlaceholderText": "Projektin nimi sivulla"})]),
        ui.HGroup({"Weight": 0}, [ui.Button({"ID": "Julkaise", "Text": "Julkaise ja avaa hallinta"})]),
        ui.Label({"Text": "<b>2. Hae leikkaus aikajanalle</b>", "Weight": 0}),
        ui.HGroup({"Weight": 0}, [ui.Label({"Text": "Projekti", "Weight": 0, "MinimumSize": [70, 0]}), ui.ComboBox({"ID": "Proj"}), ui.Button({"ID": "Paivita", "Text": "Päivitä", "Weight": 0})]),
        ui.HGroup({"Weight": 0}, [ui.Label({"Text": "Leikkaus", "Weight": 0, "MinimumSize": [70, 0]}), ui.ComboBox({"ID": "Tall"})]),
        ui.HGroup({"Weight": 0}, [ui.Button({"ID": "Rakenna", "Text": "Rakenna aikajana"}), ui.Button({"ID": "Hallinta", "Text": "Avaa hallinta selaimessa"})]),
        ui.TextEdit({"ID": "Tila", "ReadOnly": True, "PlaceholderText": "Tila ja linkit näkyvät tässä."}),
    ]))
    itm = win.GetItems(); tila_rivit = []; tallennukset = []
    def tila(t, lisaa=False):
        if lisaa: tila_rivit.append(t)
        itm["Tila"].PlainText = "\n".join(tila_rivit + ([] if lisaa else [t]))
    def asetukset():
        cfg["osoite"] = itm["Osoite"].Text.strip(); cfg["paaavain"] = itm["Avain"].Text.strip()
        if not cfg["osoite"] or not cfg["paaavain"]: raise RuntimeError("Täytä palvelimen osoite ja pääavain.")
        kirjoita_json(ASETUKSET, cfg); return cfg
    def rekisteri(): return lue_json(REKISTERI, [])
    def tayta_projektit():
        itm["Proj"].Clear()
        for r in rekisteri(): itm["Proj"].AddItem("%s (%s)" % (r["nimi"], r["luotu"]))
    def valittu():
        rek = rekisteri(); i = itm["Proj"].CurrentIndex
        if not rek or i < 0 or i >= len(rek): raise RuntimeError("Ei julkaistuja projekteja.")
        return rek[i]
    for p, _ in kans: itm["Kansio"].AddItem(p)
    nyk = mp.GetCurrentFolder()
    for i, (p, k) in enumerate(kans):
        if nyk and k.GetName() == nyk.GetName(): itm["Kansio"].CurrentIndex = i; break
    itm["Nimi"].Text = (nyk.GetName() if nyk else "") or project.GetName()
    tayta_projektit()

    def on_julkaise(ev):
        try:
            c = asetukset(); i = itm["Kansio"].CurrentIndex
            if i < 0: raise RuntimeError("Valitse kansio.")
            nimi = itm["Nimi"].Text.strip() or kans[i][0].split(" / ")[-1]
            r = julkaise(resolve, kans[i][1], nimi, c, tila)
            tila_rivit[:] = ["Julkaistu: " + r["nimi"], "Hallinta: " + r["hallinta"], "Yleinen linkki: " + r["linkki"],
                             "Luo henkilökohtaiset linkit hallintanäkymässä."]
            if r["litteroimatta"]: tila_rivit.append("Ei mukana (litteroimatta): " + ", ".join(r["litteroimatta"]))
            itm["Tila"].PlainText = "\n".join(tila_rivit); tayta_projektit(); subprocess.run(["open", r["hallinta"]])
        except Exception as e: tila("Virhe: %s" % e)
    def on_paivita(ev):
        try:
            c = asetukset(); tallennukset[:] = hae_tallennukset(c, valittu()); itm["Tall"].Clear()
            for s in tallennukset:
                itm["Tall"].AddItem("%s · %s · %s · %d lausetta · %d:%02d" % (s["who"] or "Nimetön", "lähetetty" if s["submitted"] else "luonnos",
                                    s["time"][:16].replace("T", " "), s["count"], int(s["secs"]) // 60, int(s["secs"]) % 60))
            tila("%d tallennusta." % len(tallennukset))
        except Exception as e: tila("Virhe: %s" % e)
    def on_rakenna(ev):
        try:
            c = asetukset(); i = itm["Tall"].CurrentIndex
            if i < 0 or i >= len(tallennukset): raise RuntimeError("Paina ensin Päivitä ja valitse leikkaus.")
            nimi, n, ruudut = rakenna_aikajana(resolve, c, valittu(), tallennukset[i]["file"])
            tila("Aikajana \"%s\": %d pätkää." % (nimi, n))
        except Exception as e: tila("Virhe: %s" % e)
    def on_hallinta(ev):
        try: subprocess.run(["open", valittu()["hallinta"]])
        except Exception as e: tila("Virhe: %s" % e)
    win.On.Julkaise.Clicked = on_julkaise; win.On.Paivita.Clicked = on_paivita
    win.On.Rakenna.Clicked = on_rakenna; win.On.Hallinta.Clicked = on_hallinta
    win.On.SL.Close = lambda ev: disp.ExitLoop()
    win.Show(); disp.RunLoop(); win.Hide()

if "resolve" in globals():
    try: _bmd = bmd
    except NameError: import DaVinciResolveScript as _bmd
    ikkuna(resolve, _bmd)
