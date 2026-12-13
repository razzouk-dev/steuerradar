from steuerradar.text import html_zu_text, kuerzen


def test_html_wird_zu_text():
    assert html_zu_text("<p>Erster&nbsp;Satz.</p><p>Zweiter <b>Satz</b>.</p>") == "Erster Satz.\nZweiter Satz."


def test_reiner_text_bleibt():
    assert html_zu_text("  Kein  HTML &amp; gut ") == "Kein HTML & gut"


def test_leere_werte():
    assert html_zu_text(None) is None
    assert html_zu_text("<p> </p>") is None


def test_kuerzen_schneidet_an_wortgrenze():
    assert kuerzen("eins zwei drei vier", 10) == "eins zwei …"
    assert kuerzen("kurz", 10) == "kurz"
