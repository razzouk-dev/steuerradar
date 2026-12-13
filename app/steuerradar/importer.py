"""Import: holt neue Entscheidungen von der API und speichert sie in PostgreSQL.

Aufruf von der Kommandozeile (im Container):
    python -m steuerradar.importer --tage 30
    python -m steuerradar.importer --seit 2025-01-01 --gericht BFH
"""

from __future__ import annotations

import argparse
import json
import logging
from dataclasses import asdict, dataclass
from datetime import date, timedelta

import psycopg

from . import db
from .config import lade_einstellungen
from .ris_client import RisClient, entscheidung_zu_datensatz

log = logging.getLogger(__name__)


@dataclass
class Ergebnis:
    gericht: str
    seit: str | None
    gefunden: int = 0
    neu: int = 0
    aktualisiert: int = 0
    uebersprungen: int = 0
    fehler: int = 0


def importieren(
    conn: psycopg.Connection,
    client: RisClient,
    gericht: str,
    seit: date | None,
    max_treffer: int = 2000,
    bekannte_neu_laden: bool = False,
) -> Ergebnis:
    ergebnis = Ergebnis(gericht=gericht, seit=seit.isoformat() if seit else None)
    lauf_id = db.lauf_starten(conn, gericht, seit)
    try:
        treffer = list(client.suche(gericht=gericht, seit=seit, max_treffer=max_treffer))
        ergebnis.gefunden = len(treffer)
        bekannte = (
            set() if bekannte_neu_laden else db.bekannte_dokumentnummern(conn, [t["documentNumber"] for t in treffer])
        )

        for t in treffer:
            nummer = t["documentNumber"]
            if nummer in bekannte:
                ergebnis.uebersprungen += 1
                continue
            try:
                detail = client.entscheidung(nummer)
                datensatz = entscheidung_zu_datensatz(detail, client.quelle_url(nummer))
                if db.speichern(conn, datensatz):
                    ergebnis.neu += 1
                else:
                    ergebnis.aktualisiert += 1
                conn.commit()
            except Exception:  # eine kaputte Entscheidung soll nicht den ganzen Lauf stoppen
                conn.rollback()
                ergebnis.fehler += 1
                log.exception("Fehler bei %s", nummer)

        db.lauf_beenden(
            conn,
            lauf_id,
            ergebnis.gefunden,
            ergebnis.neu,
            ergebnis.aktualisiert,
            f"{ergebnis.fehler} Fehler" if ergebnis.fehler else None,
        )
    except Exception as fehler:
        conn.rollback()
        db.lauf_beenden(conn, lauf_id, ergebnis.gefunden, ergebnis.neu, ergebnis.aktualisiert, str(fehler)[:500])
        raise
    log.info("Import fertig: %s", ergebnis)
    return ergebnis


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    einstellungen = lade_einstellungen()

    parser = argparse.ArgumentParser(description="Gerichtsentscheidungen importieren")
    parser.add_argument("--gericht", default=einstellungen.standard_gericht)
    gruppe = parser.add_mutually_exclusive_group()
    gruppe.add_argument("--tage", type=int, default=30, help="Entscheidungen der letzten N Tage")
    gruppe.add_argument("--seit", type=date.fromisoformat, help="Datum JJJJ-MM-TT")
    parser.add_argument("--max", type=int, default=2000, help="Höchstzahl Entscheidungen")
    parser.add_argument("--neu-laden", action="store_true", help="Bekannte auch neu laden")
    args = parser.parse_args()

    seit = args.seit or (date.today() - timedelta(days=args.tage))
    client = RisClient(einstellungen.ris_api_basis_url)
    with db.verbinden(einstellungen.database_url) as conn:
        ergebnis = importieren(conn, client, args.gericht, seit, args.max, args.neu_laden)
    print(json.dumps(asdict(ergebnis), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
