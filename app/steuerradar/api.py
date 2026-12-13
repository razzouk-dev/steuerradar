"""REST-API (FastAPI). Wird von n8n, PowerShell-Skripten oder anderen Tools aufgerufen.

Interaktive Doku nach dem Start:  http://localhost:8000/docs
"""

from __future__ import annotations

import secrets
from dataclasses import asdict
from datetime import date, timedelta
from typing import Annotated

import psycopg
from fastapi import Depends, FastAPI, Header, HTTPException, Query

from . import __version__, db
from .config import lade_einstellungen
from .importer import importieren
from .ris_client import RisClient

einstellungen = lade_einstellungen()
app = FastAPI(
    title="Steuer-Radar API",
    version=__version__,
    description="Aktuelle Entscheidungen des Bundesfinanzhofs – durchsuchbar und automatisierbar.",
)


def verbindung():
    with db.verbinden(einstellungen.database_url) as conn:
        yield conn


# Moderne FastAPI-Schreibweise: die Datenbankverbindung wird automatisch übergeben
Verbindung = Annotated[psycopg.Connection, Depends(verbindung)]


def token_pruefen(authorization: Annotated[str | None, Header()] = None) -> None:
    """Schreibende Endpunkte brauchen 'Authorization: Bearer <API_TOKEN>'."""
    erwartet = einstellungen.api_token
    if not erwartet:
        raise HTTPException(503, "API_TOKEN ist nicht gesetzt – Import deaktiviert")
    gesendet = (authorization or "").removeprefix("Bearer ").strip()
    if not secrets.compare_digest(gesendet, erwartet):
        raise HTTPException(401, "Ungültiges Token")


@app.get("/health")
def health(conn: Verbindung):
    conn.execute("SELECT 1")
    return {"status": "ok", "version": __version__}


@app.get("/entscheidungen")
def entscheidungen_suchen(
    conn: Verbindung,
    q: Annotated[str | None, Query(description='Suchbegriff, z. B. homeoffice "erste tätigkeitsstätte"')] = None,
    norm: Annotated[str | None, Query(description="z. B. 'EStG § 9'")] = None,
    seit: date | None = None,
    limit: Annotated[int, Query(ge=1, le=50)] = 10,
):
    if not q and not norm and not seit:
        return db.neueste(conn, limit)
    return db.suchen(conn, q, norm, seit, limit)


@app.get("/entscheidungen/{kennung:path}")
def entscheidung_abrufen(kennung: str, conn: Verbindung):
    treffer = db.abrufen(conn, kennung)
    if not treffer:
        raise HTTPException(404, f"Keine Entscheidung zu '{kennung}' gefunden")
    treffer.pop("suchtext", None)
    return treffer


@app.get("/statistik")
def statistik(conn: Verbindung):
    return db.statistik(conn)


@app.post("/import", dependencies=[Depends(token_pruefen)])
def import_starten(
    conn: Verbindung,
    tage: Annotated[int, Query(ge=1, le=3650)] = 7,
    gericht: str | None = None,
):
    """Startet einen Import. Wird von n8n täglich aufgerufen."""
    client = RisClient(einstellungen.ris_api_basis_url)
    startzeit = db.jetzt(conn)
    ergebnis = importieren(conn, client, gericht or einstellungen.standard_gericht, date.today() - timedelta(days=tage))
    antwort = asdict(ergebnis)
    # Die neuen Entscheidungen gleich mitliefern, damit n8n sie weiterleiten kann
    antwort["neue_entscheidungen"] = db.importiert_seit(conn, startzeit) if ergebnis.neu else []
    return antwort
