# Sanaleikkaus

Leikkaa puhevideo litteraatista: maalaa selaimessa lauseet, jotka haluat mukaan, järjestä ne,
kuuntele leikkaus ja vie se editointiohjelmaan ja tekstitykseksi.

Syntyi joulukuussa 2026 TM Copart- ja RM Akkulumilapiot -videoiden leikkauksessa.

## Osat

| Kansio | Mitä | Tila |
|---|---|---|
| `web/index.html` | Maalaussivu: litteraatti, ääni, puhujat, valinta, järjestys, sanatason rajaus | käytössä kahdessa projektissa |
| `resolve/vie_litteraatti.py` + `tyokalut/tuo_litteraatti.py` | Litteraatin tuonti Resolvesta: data.json + audio.mp3 | testattu Copartin klipeillä |
| `web/api.php` | Tallennus palvelimelle, henkilölinkit, hallintanäkymä | testattu paikallisella PHP-palvelimella |
| `resolve/Sanaleikkaus.py` | Resolven valikkokomento: julkaisu ja leikkauksen haku | osat testattu, kokonaisuus ei vielä oikealla palvelimella |
| `tyokalut/tekstitys.py` | .srt leikkauksesta (seuraa leikkausta, max 2 × 42 merkkiä) | testattu |
| `tyokalut/tiivista_srt.py` | .srt:n uudelleenajastus, kun taukoja poistetaan | testattu (tuottaa saman kuin Copart v7) |
| `resolve/*.py` | Resolve-skriptit: segmenttien vienti, leikkaus aikajanalle, markerit poistoiksi | koottu istunnossa ajetuista komennoista, ei vielä ajettu erillisinä tiedostoina |
| `projektit/` | Projektikohtainen data (data.json + audio). Ei mene gitiin. | |

## Litteraatin tuonti Resolvesta

1. Litteroi klipit Resolvessa (media pool > oikea klikkaus > Audio Transcription > Transcribe, puhujantunnistus päälle).
   Nimeä puhujat Resolven litteraatti-ikkunassa, niin nimet tulevat mukaan.
2. Aja `resolve/vie_litteraatti.py` (aseta alussa `BIN`, `KLIPIT`, `ULOS`). Tulos: `raaka_litteraatti.json`.
3. `python3 tyokalut/tuo_litteraatti.py raaka_litteraatti.json projektit/Nimi --nimi Nimi`
   Tekee `data.json`-tiedoston ja yhdistää klippien äänet tiedostoksi `audio.mp3` (vaatii ffmpegin).
4. Avaa `web/index.html` ja valitse nuo kaksi tiedostoa.

## Käyttö

1. **Avaa sivu.** Kaksoisklikkaa `web/index.html` tai avaa se GitHub Pagesista. Sivu kysyy projektin
   `data.json`-tiedoston ja äänitiedoston (voi myös raahata ikkunaan). Tiedostot pysyvät omalla koneella.
   Jos sivun vieressä on `data.json` ja `audio.mp3`, ne latautuvat itsestään. `?p=kansio/` lataa toisesta kansiosta.
2. **Maalaa ja järjestä.** Valinta tallentuu selaimeen projektin nimellä.
   Kortissa "Sanan napautus" vaihtaa rajauksen ja yliviivauksen välillä: yliviivattu sana jää näkyviin,
   mutta leikataan pois (lause jakautuu pätkiksi). Alt- tai Shift-napautus yliviivaa tilasta riippumatta.
3. **Vie.** "Kopioi valinta" antaa luettavan listan, "Tallenna leikkaus.json" koneluettavan.
4. **Editoriin.** `resolve/leikkaus_aikajanalle.py` rakentaa puheraidan.
5. **Tekstitys.** `python3 tyokalut/tekstitys.py data.json leikkaus.json ulos.srt --puhujat I`.
   Jos aikajanaa on muokattu käsin, vie ensin `resolve/vie_segmentit.py`:llä ja käytä sitä leikkaus.json:n tilalla.
6. **Tiivistys.** Merkitse poistettavat tauot markeripareilla, `resolve/markerit_poistoiksi.py` tulostaa välit,
   `tyokalut/tiivista_srt.py` ajastaa tekstityksen.

## Jakaminen toimittajalle tai ohjaajalle

Vaatii oman palvelimen, jossa on PHP (esim. webhotelli). Ei kirjautumista: arvaamattomat linkit ovat avaimia.

**Käyttöönotto kerran:** siirrä palvelimelle `web/index.html`, `web/api.php` ja `paaavain.php`
(sisältö `<?php return 'pitkä-satunnainen-avain';`). Sama avain ja palvelimen osoite annetaan Resolve-skriptille.

**Resolvesta (Workspace > Scripts > Sanaleikkaus):**
1. *Julkaise*: valitse kansio, jonka klipit on litteroitu. Skripti vie litteraatin, renderöi äänen, lähettää
   projektin palvelimelle ja avaa hallintanäkymän.
2. Hallinnassa *Luo linkki* jokaiselle henkilölle. Henkilökohtaisella linkillä valinta säilyy kaikilla laitteilla;
   jos kahdella laitteella muokataan yhtä aikaa, sivu kysyy kumpi versio jää.
3. *Hae leikkaus*: Päivitä, valitse tallennus ja Rakenna aikajana.

Skripti asennetaan kopioimalla `resolve/Sanaleikkaus.py` kansioon
`~/Library/Application Support/Blackmagic Design/DaVinci Resolve/Fusion/Scripts/Utility/`.
Asetukset ja julkaistujen projektien lista ovat kansiossa `~/Library/Application Support/Sanaleikkaus/`.

**Ilman Resolve-skriptiä:** `tyokalut/julkaise.py projektit/Nimi --osoite https://oma.palvelin/sanaleikkaus`
tekee `julkaisu/`-kansion käsin siirrettäväksi, ja hallinnan "Kopioi Resolve-linkki" käy
`resolve/leikkaus_aikajanalle.py`:n `LEIKKAUS`-kohtaan.

Avaimet: pääavaimella luodaan projekteja, projektin hallinta-avaimella luetaan tallennukset ja luodaan linkkejä,
henkilölinkillä luetaan ja tallennetaan vain oma valinta. Kun työ on valmis, poista palvelimelta `p/tunniste/`.

"Jaa valinta linkkinä" toimii ilman palvelintakin: valinta kulkee osoitteessa.

## data.json

```json
{"title": "Otsikko", "name": "Projekti", "fps": 25,
 "speakers": {"I": {"n": "Ismo", "c": "#2f6fb0"}},
 "clips": {"C262": {"label": "Klipin kuvaus", "start": 1590585, "o": 0.0}},
 "items": [{"id": "C262-1176", "k": "C262", "sp": "I", "w": [["sana", 1176, 1183], ["toinen", 1183, 1195]]}],
 "presets": {}}
```

- `clips.start`: klipin alkuaikakoodi ruutuina. `clips.o`: klipin alku äänitiedostossa sekunteina.
- `items`: lause kerrallaan, `w` = [sana, alkuruutu, loppuruutu] klipin alusta.

## Ei tarvitse tekoäly-APIa

Kaikki liikenne on tiedostoja. Litterointi tehdään editorin omalla litteroinnilla tai paikallisella Whisperillä.

## Seuraavaksi

- Leikkauksen vienti suoraan EDL/FCPXML-muodossa sivulta (toimii Resolvessa ja Premieressä ilman skriptejä).
- Litteraatin tuonti myös Premieren litteraatti-JSON:sta ja Whisperistä.
- Kuvataajuus pois kovakoodauksesta (sivun aikakoodinäyttö olettaa 25 fps).
- Taukojen tiivistys yhdeksi komennoksi (puhe, kuvitus ja tekstitys kerralla).
