"""Gemeinsame Test-Hilfen.

ACHTUNG: Die Testdaten hier sind ERFUNDEN (Aktenzeichen "TEST ..."). Sie haben nur die
gleiche Struktur wie die echte API, damit die Tests ohne Internet laufen.
Echte Daten holt der Import von https://testphase.rechtsinformationen.bund.de.
"""

from __future__ import annotations

import json
import os

import httpx
import pytest

from steuerradar.ris_client import RisClient

BASIS = "https://api.test"


def such_antwort(nummern: list[str], gesamt: int) -> dict:
    return {
        "@type": "hydra:PartialCollectionView",
        "totalItems": gesamt,
        "member": [{"item": {"documentNumber": n, "courtName": "BFH"}, "textMatches": []} for n in nummern],
        "view": {},
    }


DETAILS = {
    "TEST000000001": {
        "dokumentNummer": "TEST000000001",
        "ecli": "ECLI:DE:BFH:2026:U.TEST1.25.0",
        "gericht": "BFH",
        "spruchkoerper": "6. Senat",
        "dokumenttyp": "Urteil",
        "datum": "2026-11-20",
        "aktenzeichenListe": ["TEST R 1/25"],
        "titelzeile": "Häusliches Arbeitszimmer und Homeoffice-Pauschale",
        "leitsatz": "<p>1. Die Homeoffice-Pauschale kann neben ...</p><p>2. Zweiter&nbsp;Satz.</p>",
        "tenor": "Die Revision wird als unbegründet zurückgewiesen.",
        "tatbestand": "<p>Die Klägerin arbeitete von zu Hause.</p>",
        "entscheidungsgruende": "<p>Die Revision ist unbegründet.</p>",
        "normenkette": ["EStG § 4 Abs 5 S 1 Nr 6c", "EStG § 9 Abs 5"],
        "schlagwoerter": ["Homeoffice"],
    },
    "TEST000000002": {
        "dokumentNummer": "TEST000000002",
        "gericht": "BFH",
        "dokumenttyp": "Beschluss",
        "datum": "2026-10-02",
        "aktenzeichen": "TEST B 2/25",
        "titelzeile": "Umsatzsteuerbefreiung für Heilbehandlungen",
        "leitsatz": "Heilbehandlungen eines Physiotherapeuten sind steuerfrei.",
        "gruende": "Die Beschwerde hat keinen Erfolg.",
        "normenkette": ["UStG § 4 Nr 14"],
    },
}


def fake_api(seitengroesse_fehler_429: bool = False) -> httpx.MockTransport:
    """Simuliert die API. Optional antwortet sie beim ersten Aufruf mit 429."""
    zustand = {"429_gesendet": False}

    def handler(request: httpx.Request) -> httpx.Response:
        if seitengroesse_fehler_429 and not zustand["429_gesendet"]:
            zustand["429_gesendet"] = True
            return httpx.Response(429, headers={"Retry-After": "0"})
        pfad = request.url.path
        if pfad == "/v1/rechtsprechung":
            seite = int(request.url.params.get("pageIndex", 0))
            groesse = int(request.url.params.get("size", 100))
            alle = list(DETAILS)
            return httpx.Response(200, json=such_antwort(alle[seite * groesse : (seite + 1) * groesse], len(alle)))
        nummer = pfad.rsplit("/", 1)[-1]
        if nummer in DETAILS:
            return httpx.Response(200, json=DETAILS[nummer])
        return httpx.Response(404)

    return httpx.MockTransport(handler)


@pytest.fixture
def client() -> RisClient:
    return RisClient(BASIS, http=httpx.Client(transport=fake_api()), pause_sekunden=0)


@pytest.fixture
def conn():
    """Echte PostgreSQL-Verbindung – nur wenn TEST_DATABASE_URL gesetzt ist (z. B. in der CI)."""
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL nicht gesetzt – Datenbanktests übersprungen")
    from steuerradar import db

    with db.verbinden(url) as c:
        with open(os.path.join(os.path.dirname(__file__), "..", "..", "db", "init.sql"), encoding="utf-8") as f:
            c.execute("DROP TABLE IF EXISTS entscheidungen, importlaeufe")
            c.execute(f.read())
        c.commit()
        yield c


def als_json(obj) -> str:
    return json.dumps(obj, default=str, ensure_ascii=False)
