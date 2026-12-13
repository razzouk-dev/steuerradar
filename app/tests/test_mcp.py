"""Prüft, dass der MCP-Server seine Werkzeuge anbietet und echte Antworten aus der DB liefert."""

import asyncio
import os

from steuerradar import mcp_server
from steuerradar.config import Einstellungen
from steuerradar.importer import importieren


def test_werkzeuge_sind_registriert():
    namen = {t.name for t in asyncio.run(mcp_server.mcp.list_tools())}
    assert namen == {"suche_entscheidungen", "neueste_entscheidungen", "entscheidung_lesen", "datenbank_statistik"}


def test_suche_und_lesen(conn, client, monkeypatch):
    importieren(conn, client, "BFH", None)
    monkeypatch.setattr(mcp_server, "einstellungen", Einstellungen(os.environ["TEST_DATABASE_URL"], "", "BFH", None))
    treffer = mcp_server.suche_entscheidungen(suchbegriff="Homeoffice")
    assert treffer[0]["aktenzeichen"] == "TEST R 1/25"

    volltext = mcp_server.entscheidung_lesen("TEST R 1/25", max_zeichen=20)
    assert volltext["tenor"].startswith("Die Revision")
    assert volltext["gruende"].endswith("…")

    assert "fehler" in mcp_server.entscheidung_lesen("GIBT ES NICHT")
