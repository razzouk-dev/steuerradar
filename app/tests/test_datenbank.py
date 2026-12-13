"""Tests mit echter PostgreSQL-Datenbank (laufen in der CI, lokal nur mit TEST_DATABASE_URL)."""

from datetime import date

from steuerradar import db
from steuerradar.importer import importieren


def test_import_und_zweiter_lauf_ueberspringt(conn, client):
    erster = importieren(conn, client, "BFH", date(2026, 1, 1))
    assert (erster.gefunden, erster.neu, erster.fehler) == (2, 2, 0)

    zweiter = importieren(conn, client, "BFH", date(2026, 1, 1))
    assert (zweiter.neu, zweiter.uebersprungen) == (0, 2)

    neu_geladen = importieren(conn, client, "BFH", date(2026, 1, 1), bekannte_neu_laden=True)
    assert (neu_geladen.neu, neu_geladen.aktualisiert) == (0, 2)


def test_deutsche_volltextsuche_findet_wortformen(conn, client):
    importieren(conn, client, "BFH", None)
    # "Heilbehandlung" (Einzahl) findet "Heilbehandlungen" dank deutschem Stemming
    treffer = db.suchen(conn, "Heilbehandlung")
    assert [t["dokumentnummer"] for t in treffer] == ["TEST000000002"]


def test_suche_nach_norm(conn, client):
    importieren(conn, client, "BFH", None)
    treffer = db.suchen(conn, norm="EStG § 9")
    assert treffer[0]["aktenzeichen"] == ["TEST R 1/25"]


def test_abrufen_per_aktenzeichen(conn, client):
    importieren(conn, client, "BFH", None)
    assert db.abrufen(conn, "TEST B 2/25")["dokumentnummer"] == "TEST000000002"
    assert db.abrufen(conn, "gibt es nicht") is None


def test_statistik_und_importprotokoll(conn, client):
    importieren(conn, client, "BFH", None)
    s = db.statistik(conn)
    assert s["gesamt"]["anzahl"] == 2
    assert s["letzter_import"]["neu"] == 2
    assert {n["norm"] for n in s["haeufigste_normen"]} == {"EStG § 4", "EStG § 9", "UStG § 4"}
