"""Tests der REST-API mit echter Datenbank und simulierter Rechtsprechungs-API."""

import pytest
from fastapi.testclient import TestClient

from steuerradar import api
from steuerradar.config import Einstellungen


@pytest.fixture
def web(conn, client, monkeypatch):
    monkeypatch.setattr(api, "einstellungen", Einstellungen("unbenutzt", "https://api.test", "BFH", "geheim"))
    monkeypatch.setattr(api, "RisClient", lambda _url: client)
    api.app.dependency_overrides[api.verbindung] = lambda: conn
    yield TestClient(api.app)
    api.app.dependency_overrides.clear()


def test_import_braucht_token(web):
    assert web.post("/import").status_code == 401
    assert web.post("/import", headers={"Authorization": "Bearer falsch"}).status_code == 401


def test_import_suche_und_abruf(web):
    antwort = web.post("/import?tage=365", headers={"Authorization": "Bearer geheim"})
    assert antwort.status_code == 200
    daten = antwort.json()
    assert daten["neu"] == 2
    assert len(daten["neue_entscheidungen"]) == 2

    treffer = web.get("/entscheidungen", params={"q": "Homeoffice"}).json()
    assert treffer[0]["aktenzeichen"] == ["TEST R 1/25"]

    # Aktenzeichen mit Schrägstrich funktioniert als Pfad
    einzel = web.get("/entscheidungen/TEST R 1/25")
    assert einzel.status_code == 200
    assert "suchtext" not in einzel.json()

    assert web.get("/entscheidungen/XYZ").status_code == 404
    assert web.get("/health").json()["status"] == "ok"
