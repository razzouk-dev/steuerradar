from datetime import date

import httpx

from steuerradar.ris_client import RisClient, entscheidung_zu_datensatz
from tests.conftest import BASIS, DETAILS, fake_api


def test_suche_blaettert_durch_alle_seiten():
    client = RisClient(BASIS, http=httpx.Client(transport=fake_api()), pause_sekunden=0)
    treffer = list(client.suche("BFH", seit=date(2026, 1, 1), seitengroesse=1))
    assert [t["documentNumber"] for t in treffer] == list(DETAILS)


def test_suche_respektiert_max_treffer(client):
    assert len(list(client.suche("BFH", max_treffer=1))) == 1


def test_wiederholung_bei_429():
    client = RisClient(BASIS, http=httpx.Client(transport=fake_api(seitengroesse_fehler_429=True)), pause_sekunden=0)
    assert client.entscheidung("TEST000000001")["dokumentNummer"] == "TEST000000001"


def test_mapping_urteil(client):
    d = entscheidung_zu_datensatz(client.entscheidung("TEST000000001"), "https://x/1")
    assert d["datum"] == date(2026, 11, 20)
    assert d["aktenzeichen"] == ["TEST R 1/25"]
    assert d["leitsatz"] == "1. Die Homeoffice-Pauschale kann neben ...\n2. Zweiter Satz."
    assert "Die Klägerin" in d["gruende"] and "unbegründet" in d["gruende"]
    assert d["normen"][1] == "EStG § 9 Abs 5"


def test_mapping_beschluss_mit_einzelnem_aktenzeichen(client):
    d = entscheidung_zu_datensatz(client.entscheidung("TEST000000002"), "https://x/2")
    assert d["aktenzeichen"] == ["TEST B 2/25"]
    assert d["schlagwoerter"] == []
    assert d["gruende"] == "Die Beschwerde hat keinen Erfolg."


def test_quelle_url(client):
    assert client.quelle_url("ABC") == f"{BASIS}/gerichtsentscheidungen/ABC"
