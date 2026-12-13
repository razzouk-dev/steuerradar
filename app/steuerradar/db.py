"""Alles, was mit PostgreSQL zu tun hat.

Wichtig: Benutzereingaben werden NIE per String-Verkettung in SQL eingebaut,
sondern immer als Parameter (%(name)s) übergeben – so ist SQL-Injection ausgeschlossen.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

import psycopg
from psycopg.rows import dict_row

SPALTEN = (
    "dokumentnummer",
    "ecli",
    "gericht",
    "spruchkoerper",
    "dokumenttyp",
    "datum",
    "aktenzeichen",
    "titelzeile",
    "leitsatz",
    "tenor",
    "gruende",
    "normen",
    "schlagwoerter",
    "quelle_url",
)


def verbinden(database_url: str) -> psycopg.Connection:
    return psycopg.connect(database_url, row_factory=dict_row)


def speichern(conn: psycopg.Connection, datensatz: dict[str, Any]) -> bool:
    """Fügt eine Entscheidung ein oder aktualisiert sie. Gibt True zurück, wenn sie neu war."""
    spalten = ", ".join(SPALTEN)
    werte = ", ".join(f"%({s})s" for s in SPALTEN)
    aktualisieren = ", ".join(f"{s} = EXCLUDED.{s}" for s in SPALTEN if s != "dokumentnummer")
    sql = f"""
        INSERT INTO entscheidungen ({spalten}) VALUES ({werte})
        ON CONFLICT (dokumentnummer) DO UPDATE SET {aktualisieren}, aktualisiert_am = now()
        RETURNING (xmax = 0) AS neu
    """  # noqa: S608 – nur feste Spaltennamen, Werte sind Parameter
    zeile = conn.execute(sql, datensatz).fetchone()
    return bool(zeile and zeile["neu"])


def bekannte_dokumentnummern(conn: psycopg.Connection, nummern: list[str]) -> set[str]:
    if not nummern:
        return set()
    zeilen = conn.execute(
        "SELECT dokumentnummer FROM entscheidungen WHERE dokumentnummer = ANY(%s)", (nummern,)
    ).fetchall()
    return {z["dokumentnummer"] for z in zeilen}


def lauf_starten(conn: psycopg.Connection, gericht: str, seit: date | None) -> int:
    zeile = conn.execute(
        "INSERT INTO importlaeufe (gericht, seit) VALUES (%s, %s) RETURNING id", (gericht, seit)
    ).fetchone()
    conn.commit()
    return zeile["id"]


def lauf_beenden(
    conn: psycopg.Connection, lauf_id: int, gefunden: int, neu: int, aktualisiert: int, fehler: str | None = None
) -> None:
    conn.execute(
        """UPDATE importlaeufe
           SET beendet_am = now(), gefunden = %s, neu = %s, aktualisiert = %s, fehler = %s
           WHERE id = %s""",
        (gefunden, neu, aktualisiert, fehler, lauf_id),
    )
    conn.commit()


# ----------------------------------------------------------------- Abfragen
def suchen(
    conn: psycopg.Connection,
    suchbegriff: str | None = None,
    norm: str | None = None,
    seit: date | None = None,
    limit: int = 10,
) -> list[dict[str, Any]]:
    """Deutsche Volltextsuche. websearch_to_tsquery versteht Google-ähnliche Eingaben,
    z. B.  homeoffice "erste tätigkeitsstätte" -arbeitszimmer"""
    bedingungen = ["TRUE"]
    params: dict[str, Any] = {"limit": max(1, min(limit, 50))}
    rang = "0"
    if suchbegriff:
        bedingungen.append("suchtext @@ websearch_to_tsquery('german', %(q)s)")
        rang = "ts_rank(suchtext, websearch_to_tsquery('german', %(q)s))"
        params["q"] = suchbegriff
    if norm:
        # z. B. norm="EStG § 9" findet "EStG § 9 Abs 1 S 3 Nr 4"
        bedingungen.append("EXISTS (SELECT 1 FROM unnest(normen) n WHERE n ILIKE %(norm)s)")
        params["norm"] = f"%{norm}%"
    if seit:
        bedingungen.append("datum >= %(seit)s")
        params["seit"] = seit

    sql = f"""
        SELECT dokumentnummer, gericht, dokumenttyp, datum, aktenzeichen, titelzeile,
               leitsatz, normen, quelle_url, {rang} AS relevanz
        FROM entscheidungen
        WHERE {" AND ".join(bedingungen)}
        ORDER BY relevanz DESC, datum DESC NULLS LAST
        LIMIT %(limit)s
    """  # noqa: S608 – Bedingungen sind feste Texte, Werte sind Parameter
    return conn.execute(sql, params).fetchall()


def neueste(conn: psycopg.Connection, limit: int = 10) -> list[dict[str, Any]]:
    return conn.execute(
        """SELECT dokumentnummer, gericht, dokumenttyp, datum, aktenzeichen, titelzeile,
                  leitsatz, normen, quelle_url
           FROM entscheidungen ORDER BY datum DESC NULLS LAST LIMIT %s""",
        (max(1, min(limit, 50)),),
    ).fetchall()


def jetzt(conn: psycopg.Connection) -> datetime:
    """Aktuelle Uhrzeit der Datenbank (vermeidet Probleme mit abweichenden Container-Uhren)."""
    return conn.execute("SELECT now() AS t").fetchone()["t"]


def importiert_seit(conn: psycopg.Connection, zeitpunkt: datetime) -> list[dict[str, Any]]:
    """Entscheidungen, die seit dem Zeitpunkt NEU in die Datenbank kamen."""
    return conn.execute(
        """SELECT aktenzeichen, datum, dokumenttyp, titelzeile, quelle_url
           FROM entscheidungen WHERE importiert_am >= %s
           ORDER BY datum DESC NULLS LAST LIMIT 50""",
        (zeitpunkt,),
    ).fetchall()


def abrufen(conn: psycopg.Connection, kennung: str) -> dict[str, Any] | None:
    """Sucht per Dokumentnummer, ECLI oder Aktenzeichen (z. B. 'VI R 4/23')."""
    return conn.execute(
        """SELECT * FROM entscheidungen
           WHERE dokumentnummer = %(k)s OR ecli = %(k)s OR %(k)s = ANY(aktenzeichen)
           ORDER BY datum DESC NULLS LAST LIMIT 1""",
        {"k": kennung.strip()},
    ).fetchone()


def statistik(conn: psycopg.Connection) -> dict[str, Any]:
    gesamt = conn.execute(
        "SELECT count(*) AS anzahl, min(datum) AS aelteste, max(datum) AS neueste FROM entscheidungen"
    ).fetchone()
    top_normen = conn.execute(
        """SELECT split_part(n, ' ', 1) || ' ' || split_part(n, ' ', 2) || ' ' || split_part(n, ' ', 3)
                  AS norm, count(*) AS anzahl
           FROM entscheidungen, unnest(normen) n
           GROUP BY 1 ORDER BY 2 DESC LIMIT 10"""
    ).fetchall()
    letzter_lauf = conn.execute("SELECT * FROM importlaeufe ORDER BY gestartet_am DESC LIMIT 1").fetchone()
    return {"gesamt": gesamt, "haeufigste_normen": top_normen, "letzter_import": letzter_lauf}
