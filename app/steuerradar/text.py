"""Hilfsfunktionen für Texte aus der API.

Manche Textfelder (Leitsatz, Gründe, ...) können HTML-Auszeichnungen enthalten.
Für Datenbank und Volltextsuche wollen wir reinen Text.
"""

import html
import re
from html.parser import HTMLParser

# Tags, nach denen ein Zeilenumbruch sinnvoll ist
_BLOCK_TAGS = {"p", "div", "br", "li", "tr", "h1", "h2", "h3", "h4", "dt", "dd", "section"}


class _TextSammler(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.teile: list[str] = []

    def handle_starttag(self, tag, attrs):  # noqa: ARG002
        if tag in _BLOCK_TAGS:
            self.teile.append("\n")

    def handle_endtag(self, tag):
        if tag in _BLOCK_TAGS:
            self.teile.append("\n")

    def handle_data(self, data):
        self.teile.append(data)


def html_zu_text(wert: str | None) -> str | None:
    """Wandelt HTML in lesbaren Text um. Reiner Text bleibt unverändert (bis auf Leerzeichen)."""
    if wert is None:
        return None
    if "<" not in wert:
        text = html.unescape(wert)
    else:
        sammler = _TextSammler()
        sammler.feed(wert)
        sammler.close()
        text = "".join(sammler.teile)
    # Mehrfache Leerzeichen/Leerzeilen zusammenfassen
    text = re.sub(r"[ \t ]+", " ", text)
    text = re.sub(r"\s*\n\s*", "\n", text)
    text = text.strip()
    return text or None


def kuerzen(text: str | None, max_zeichen: int = 600) -> str:
    """Kürzt Text für Vorschauen, ohne mitten im Wort abzuschneiden."""
    if not text:
        return ""
    if len(text) <= max_zeichen:
        return text
    schnitt = text[:max_zeichen].rsplit(" ", 1)[0]
    return schnitt + " …"
