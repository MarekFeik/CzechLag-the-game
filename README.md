# Boj o Prahu 🗺️🃏

Real-time webová aplikace (PWA) pro terénní strategickou hru po Praze, inspirovaná formátem *Jet Lag: The Game*. Aplikace řídí celý průběh hry bez nutnosti centrálního Game Mastera – spravuje týmové karty úkolů, počítá body v jednotlivých pražských obvodech, vyhodnocuje územní převahu a v reálném čase synchronizuje stav mezi všemi hráči.

https://instances-tall-outer-administrator.trycloudflare.com/

---

## Hlavní funkce

* **Interaktivní mapa 22 správních obvodů Prahy:** Vykreslení přesných hranic podle dat ČÚZK RÚIAN (včetně nespojitých částí), průběžné přebarvování podle vedoucího týmu, přehled bodů a historie v popup okně i živá GPS poloha hráče.
* **Sdílená ruka karet (5 karet na tým):** Automatické dobírání úkolů bez opakování, zvýraznění nově dobraných karet pro všechny členy týmu, podpora pevných i proměnlivých bodů, zahození karty i výměna celé ruky (*mulligan*) s nastavitelným cooldownem a penalizací.
* **Automatická detekce obvodu podle GPS:** Při plnění úkolu aplikace sama určí správní obvod Praha 1–22 podle aktuální polohy (bod v polygonu s záložním výpočtem nejbližšího středu).
* **Přehledová matice a žebříček:** Žebříček týmů podle počtu ovládaných obvodů a celkové rozlohy ($\text{km}^2$) + přehledná matice bodů v jednotlivých částech Prahy s výpočtem ztráty na vedení.
* **Synchronizace v reálném čase (SSE):** Okamžitá aktualizace mapy, ruky i chronologického logu událostí přes Server-Sent Events bez nutnosti ručního obnovování stránky.
* **Vestavěná administrace (`/admin`):** Správa týmů a PINů, nastavení konce hry a pravidel cooldownu, ruční úpravy bodů a rozloh, hromadný import/export balíčku úkolů (JSON / CSV), moderování logu a reset hry.

---

## Technologický stack

* **Backend:** Python 3.12, FastAPI, Uvicorn, SQLite
* **Frontend:** Vanilla HTML/CSS/JS, Leaflet.js (OpenStreetMap), Web App Manifest
* **Geodata:** ČÚZK RÚIAN (`SpravniObvodVHlavnimMestePraze`, EPSG:4326)
* **Infrastruktura:** Docker & Docker Compose, reverzní tunel (`cloudflared` / Tailscale) pro HTTPS přístup z mobilních zařízení

---

## Struktura projektu

```text
boj-o-prahu/
├── app.py                # FastAPI backend, SQLite databáze, herní logika a SSE stream
├── static/
│   ├── index.html        # Single-page aplikace (hra i administrace)
│   └── manifest.json     # Konfigurace pro instalaci jako mobilní PWA
├── srcipts/
│   ├── build_geojson.py  # Převedení souřadnic do WGS84 a uložení
│   └── fetch_ruian.py    # Stáhnutí a filtrace dat o městských částech
├── data/                 # Perzistentní Docker volume (není verzováno v Gitu)
│   ├── game.db           # SQLite databáze se stavem hry, týmy a kartami
│   └── praha.geojson     # GeoJSON hranice 22 správních obvodů Prahy
├── Dockerfile
├── docker-compose.yml
└── README.md
