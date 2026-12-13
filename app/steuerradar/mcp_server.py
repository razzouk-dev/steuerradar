"""MCP-Server: macht die Urteilsdatenbank für KI-Assistenten nutzbar.

MCP (Model Context Protocol) ist ein offener Standard, über den KI-Assistenten wie
Claude Desktop oder Microsoft Copilot Studio Werkzeuge aufrufen können.
Der Assistent kann damit z. B. fragen: "Gibt es neue BFH-Urteile zum Homeoffice?"
und bekommt echte Daten aus unserer Datenbank – mit Aktenzeichen und Quellenlink.

Start (stdio, für Claude Desktop):
    docker exec -i steuerradar-app python -m steuerradar.mcp_server
"""

from __future__ import annotations

from datetime import date
from typing import Any

from mcp.server.mcpserver import MCPServer

from . import db
from .config import lade_einstellungen
from .text import kuerzen

einstellungen = lade_einstellungen()

mcp = MCPServer(
    name="steuer-radar",
    instructions=(
        "Durchsucht Entscheidungen des Bundesfinanzhofs (BFH) aus der offiziellen "
        "Rechtsprechungsdatenbank des Bundes. Nenne in Antworten immer Aktenzeichen, Datum "
        "und den Quellenlink. Die Daten ersetzen keine steuerliche Beratung."
    ),
)


def _kurzform(e: dict[str, Any]) -> dict[str, Any]:
    return {
        "aktenzeichen": ", ".join(e.get("aktenzeichen") or []),
        "datum": e["datum"].isoformat() if e.get("datum") else None,
        "typ": e.get("dokumenttyp"),
        "titel": e.get("titelzeile"),
        "leitsatz": kuerzen(e.get("leitsatz"), 500),
        "normen": (e.get("normen") or [])[:5],
        "quelle": e.get("quelle_url"),
        "dokumentnummer": e.get("dokumentnummer"),
    }


@mcp.tool()
def suche_entscheidungen(
    suchbegriff: str | None = None,
    norm: str | None = None,
    seit: str | None = None,
    anzahl: int = 5,
) -> list[dict[str, Any]]:
    """Volltextsuche in BFH-Entscheidungen.

    Args:
        suchbegriff: Stichworte, z. B. 'Homeoffice Pauschale' oder '"doppelte Haushaltsführung"'.
        norm: Gesetzesnorm, z. B. 'EStG § 9' oder 'UStG § 4'.
        seit: Nur Entscheidungen ab diesem Datum (JJJJ-MM-TT).
        anzahl: Anzahl Treffer (1–20).
    """
    seit_datum = date.fromisoformat(seit) if seit else None
    with db.verbinden(einstellungen.database_url) as conn:
        treffer = db.suchen(conn, suchbegriff, norm, seit_datum, min(max(anzahl, 1), 20))
    return [_kurzform(e) for e in treffer]


@mcp.tool()
def neueste_entscheidungen(anzahl: int = 5) -> list[dict[str, Any]]:
    """Die zuletzt veröffentlichten BFH-Entscheidungen (neueste zuerst)."""
    with db.verbinden(einstellungen.database_url) as conn:
        return [_kurzform(e) for e in db.neueste(conn, min(max(anzahl, 1), 20))]


@mcp.tool()
def entscheidung_lesen(kennung: str, max_zeichen: int = 8000) -> dict[str, Any]:
    """Volltext einer Entscheidung (Leitsatz, Tenor, Gründe).

    Args:
        kennung: Aktenzeichen (z. B. 'VI R 4/23'), ECLI oder Dokumentnummer.
        max_zeichen: Gründe werden auf diese Länge gekürzt.
    """
    with db.verbinden(einstellungen.database_url) as conn:
        e = db.abrufen(conn, kennung)
    if not e:
        return {"fehler": f"Keine Entscheidung zu '{kennung}' in der Datenbank."}
    return {
        **_kurzform(e),
        "leitsatz": e.get("leitsatz"),
        "tenor": e.get("tenor"),
        "gruende": kuerzen(e.get("gruende"), max_zeichen),
        "schlagwoerter": e.get("schlagwoerter"),
    }


@mcp.tool()
def datenbank_statistik() -> dict[str, Any]:
    """Wie viele Entscheidungen sind gespeichert, welche Normen sind am häufigsten, wann lief der letzte Import?"""
    with db.verbinden(einstellungen.database_url) as conn:
        s = db.statistik(conn)
    gesamt = s["gesamt"]
    lauf = s["letzter_import"]
    return {
        "anzahl": gesamt["anzahl"],
        "zeitraum": [str(gesamt["aelteste"]), str(gesamt["neueste"])],
        "haeufigste_normen": s["haeufigste_normen"],
        "letzter_import": str(lauf["beendet_am"] or lauf["gestartet_am"]) if lauf else None,
    }


if __name__ == "__main__":
    mcp.run()  # Standard: stdio
