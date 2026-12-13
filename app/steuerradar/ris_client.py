"""Client für die Rechtsprechungs-API des Bundes (rechtsinformationen.bund.de).

Die API ist öffentlich und braucht keinen Schlüssel. Wichtige Endpunkte:

    GET /v1/rechtsprechung                    Suche (Filter: court, dateFrom, searchTerm, ...)
    GET /v1/rechtsprechung/{dokumentnummer}   Volltext und Metadaten einer Entscheidung

Doku: https://docs.rechtsinformationen.bund.de
"""

from __future__ import annotations

import logging
import time
from collections.abc import Iterator
from datetime import date
from typing import Any

import httpx

from .text import html_zu_text

log = logging.getLogger(__name__)

# Höflich bleiben: kurze Pause zwischen Anfragen an eine öffentliche Behörden-API
STANDARD_PAUSE_SEKUNDEN = 0.3


class RisApiFehler(RuntimeError):
    """Die API hat auch nach mehreren Versuchen nicht geantwortet."""


class RisClient:
    def __init__(
        self,
        basis_url: str,
        http: httpx.Client | None = None,
        pause_sekunden: float = STANDARD_PAUSE_SEKUNDEN,
        max_versuche: int = 4,
    ) -> None:
        self.basis_url = basis_url.rstrip("/")
        self.http = http or httpx.Client(
            timeout=30.0,
            headers={"User-Agent": "steuerradar/0.1 (Portfolio-Projekt; GitHub)"},
        )
        self.pause_sekunden = pause_sekunden
        self.max_versuche = max_versuche

    # ------------------------------------------------------------------ intern
    def _get(self, pfad: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        """GET-Anfrage mit automatischer Wiederholung bei 429 (zu viele Anfragen) und 5xx."""
        url = f"{self.basis_url}{pfad}"
        for versuch in range(1, self.max_versuche + 1):
            try:
                antwort = self.http.get(url, params=params)
            except httpx.TransportError as fehler:
                wartezeit = 2**versuch
                log.warning("Netzwerkfehler (%s), neuer Versuch in %ss", fehler, wartezeit)
                time.sleep(wartezeit)
                continue

            if antwort.status_code == 429 or antwort.status_code >= 500:
                wartezeit = _retry_after(antwort) or 2**versuch
                log.warning("HTTP %s von %s, neuer Versuch in %ss", antwort.status_code, url, wartezeit)
                time.sleep(wartezeit)
                continue

            antwort.raise_for_status()
            time.sleep(self.pause_sekunden)
            return antwort.json()

        raise RisApiFehler(f"Keine Antwort von {url} nach {self.max_versuche} Versuchen")

    # --------------------------------------------------------------- öffentlich
    def suche(
        self,
        gericht: str,
        seit: date | None = None,
        bis: date | None = None,
        suchbegriff: str | None = None,
        seitengroesse: int = 100,
        max_treffer: int = 2000,
    ) -> Iterator[dict[str, Any]]:
        """Liefert Suchtreffer (Kurzinfos) – neueste zuerst – Seite für Seite."""
        params: dict[str, Any] = {"court": gericht, "sort": "-date", "size": seitengroesse}
        if seit:
            params["dateFrom"] = seit.isoformat()
        if bis:
            params["dateTo"] = bis.isoformat()
        if suchbegriff:
            params["searchTerm"] = suchbegriff

        geliefert = 0
        seite = 0
        while geliefert < max_treffer:
            daten = self._get("/v1/rechtsprechung", {**params, "pageIndex": seite})
            mitglieder = daten.get("member") or []
            if not mitglieder:
                return
            for mitglied in mitglieder:
                treffer = mitglied.get("item") or {}
                if treffer.get("documentNumber"):
                    yield treffer
                    geliefert += 1
                    if geliefert >= max_treffer:
                        return
            if (seite + 1) * seitengroesse >= int(daten.get("totalItems", 0)):
                return
            seite += 1

    def entscheidung(self, dokumentnummer: str) -> dict[str, Any]:
        """Lädt Volltext und Metadaten einer einzelnen Entscheidung."""
        return self._get(f"/v1/rechtsprechung/{dokumentnummer}")

    def quelle_url(self, dokumentnummer: str) -> str:
        """Link für Menschen (Webseite des Portals)."""
        return f"{self.basis_url}/gerichtsentscheidungen/{dokumentnummer}"


def _retry_after(antwort: httpx.Response) -> int | None:
    wert = antwort.headers.get("Retry-After")
    if wert and wert.isdigit():
        return min(int(wert), 60)
    return None


def _liste(wert: Any) -> list[str]:
    if not wert:
        return []
    if isinstance(wert, str):
        return [wert]
    return [str(x) for x in wert if x]


def entscheidung_zu_datensatz(detail: dict[str, Any], quelle_url: str) -> dict[str, Any]:
    """Übersetzt die API-Antwort (deutsche Feldnamen) in unser Datenbankformat."""
    gruende_teile = [html_zu_text(detail.get(feld)) for feld in ("tatbestand", "entscheidungsgruende", "gruende")]
    gruende = "\n\n".join(t for t in gruende_teile if t) or None

    aktenzeichen = _liste(detail.get("aktenzeichenListe")) or _liste(detail.get("aktenzeichen"))
    datum = detail.get("datum")

    return {
        "dokumentnummer": detail["dokumentNummer"],
        "ecli": detail.get("ecli"),
        "gericht": detail.get("gericht") or detail.get("courtName") or "unbekannt",
        "spruchkoerper": detail.get("spruchkoerper"),
        "dokumenttyp": detail.get("dokumenttyp"),
        "datum": date.fromisoformat(datum) if datum else None,
        "aktenzeichen": aktenzeichen,
        "titelzeile": html_zu_text(detail.get("titelzeile") or detail.get("kurztitel")),
        "leitsatz": html_zu_text(detail.get("leitsatz") or detail.get("orientierungssatz")),
        "tenor": html_zu_text(detail.get("tenor")),
        "gruende": gruende,
        "normen": _liste(detail.get("normenkette")),
        "schlagwoerter": _liste(detail.get("schlagwoerter")),
        "quelle_url": quelle_url,
    }
