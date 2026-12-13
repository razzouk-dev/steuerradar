## Was ändert sich?

<!-- Kurz beschreiben: Was und warum? -->

## Code-Review-Checkliste

**Funktion**
- [ ] Die Änderung macht, was beschrieben ist – lokal ausprobiert
- [ ] Neue Logik hat Tests; `pytest` läuft grün

**Sicherheit**
- [ ] Keine Passwörter, Tokens oder personenbezogenen Daten im Code oder in Logs
- [ ] SQL nur mit Parametern (`%(name)s`), nie per String-Verkettung mit Eingaben
- [ ] Neue Endpunkte, die Daten ändern, sind mit Token geschützt

**Betrieb**
- [ ] Neue Einstellungen stehen in `.env.example` und in der README
- [ ] Datenbankänderungen sind abwärtskompatibel oder es gibt eine Migrationsanleitung
- [ ] Externe APIs: Timeouts und Fehlerbehandlung vorhanden

**Lesbarkeit**
- [ ] Verständliche Namen, Kommentare erklären das *Warum*
- [ ] `ruff check` und `ruff format --check` ohne Fehler
