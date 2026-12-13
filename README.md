# ⚖️ Steuer-Radar

**Aktuelle Entscheidungen des Bundesfinanzhofs (BFH) automatisch sammeln, durchsuchen und per KI abfragen.**

Steuerkanzleien müssen neue BFH-Urteile im Blick behalten. Steuer-Radar holt sie jeden Werktag
automatisch aus der **offiziellen Rechtsprechungsdatenbank des Bundes**, speichert sie in PostgreSQL
mit deutscher Volltextsuche und macht sie über eine REST-API und einen **MCP-Server** für
KI-Assistenten (Claude Desktop, Microsoft Copilot Studio u. a.) nutzbar.

> Beispiel-Frage an den KI-Assistenten: *„Gab es in den letzten drei Monaten BFH-Urteile zur Homeoffice-Pauschale? Fasse die Leitsätze zusammen."*
> Der Assistent ruft dafür das Werkzeug `suche_entscheidungen` auf und antwortet mit echten Aktenzeichen und Quellenlinks.

![CI](https://github.com/razzouk-dev/steuerradar/actions/workflows/ci.yml/badge.svg)

---

## Inhalt

- [Wie es funktioniert](#wie-es-funktioniert)
- [Was das Projekt zeigt](#was-das-projekt-zeigt)
- [Schnellstart (ca. 15 Minuten)](#schnellstart-ca-15-minuten)
- [KI-Assistent anbinden (MCP)](#ki-assistent-anbinden-mcp)
- [Automatisierung mit n8n](#automatisierung-mit-n8n)
- [PowerShell-Beispiel](#powershell-beispiel)
- [Projektstruktur](#projektstruktur)
- [Tests](#tests)
- [Datenquelle und Lizenz](#datenquelle-und-lizenz)
- [Ideen für Erweiterungen](#ideen-für-erweiterungen)

---

## Wie es funktioniert

```mermaid
flowchart LR
    RIS["Rechtsprechungs-API des Bundes<br/>rechtsinformationen.bund.de"]
    N8N["n8n<br/>Zeitplan Mo–Fr 7:00"]
    APP["Python-App<br/>FastAPI + Import"]
    DB[("PostgreSQL<br/>Volltextsuche Deutsch")]
    MCP["MCP-Server"]
    KI["KI-Assistent<br/>Claude / Copilot"]
    PS["PowerShell / Excel"]
    TEAMS["Teams-Kanal<br/>(optional)"]

    N8N -- "POST /import" --> APP
    APP -- "HTTPS, JSON" --> RIS
    APP --> DB
    MCP --> DB
    KI -- "Werkzeug-Aufrufe" --> MCP
    PS -- "GET /entscheidungen" --> APP
    N8N -- "neue Urteile" --> TEAMS
```

1. **n8n** ruft jeden Werktag um 7 Uhr `POST /import` der App auf.
2. Die **App** fragt die öffentliche API nach neuen BFH-Entscheidungen, lädt jeweils den Volltext und
   speichert ihn in **PostgreSQL**. Bereits bekannte Entscheidungen werden übersprungen.
3. PostgreSQL baut automatisch einen **deutschen Suchindex** (findet z. B. „Heilbehandlung" auch in „Heilbehandlungen").
4. Gibt es Neues, baut n8n eine Nachricht und kann sie an einen **Teams-Kanal** senden.
5. Der **MCP-Server** erlaubt KI-Assistenten, die Datenbank zu durchsuchen und Urteile zu lesen.

Alle Dienste laufen in **Docker** und starten mit einem Befehl.

## Was das Projekt zeigt

| Thema | Wo im Projekt |
|---|---|
| Automatisierungsplattform (n8n) | [`n8n/taeglicher-import.json`](n8n/taeglicher-import.json) – Zeitplan, HTTP-Aufruf, Verzweigung, Code-Knoten, Wiederholung bei Fehlern |
| API-Anbindung | [`ris_client.py`](app/steuerradar/ris_client.py) – Blättern durch Ergebnisse, Wiederholung bei HTTP 429/5xx, `Retry-After` |
| Backend / eigene API | [`api.py`](app/steuerradar/api.py) – FastAPI mit Token-Schutz und automatischer Doku |
| SQL / PostgreSQL | [`db/init.sql`](db/init.sql), [`db.py`](app/steuerradar/db.py) – Upsert, GIN-Index, `tsvector`, gewichtete Volltextsuche, parametrisierte Abfragen |
| KI-Integration (MCP) | [`mcp_server.py`](app/steuerradar/mcp_server.py) – 4 Werkzeuge für KI-Assistenten |
| Skripting | Python, [PowerShell](scripts/Get-NeueBfhUrteile.ps1), [Bash](scripts/backup.sh) |
| Linux / Docker / Serverbetrieb | [`docker-compose.yml`](docker-compose.yml), [`Dockerfile`](app/Dockerfile) (läuft nicht als root), Healthchecks, [Betriebshandbuch](docs/BETRIEB.md) |
| Backup | [`scripts/backup.sh`](scripts/backup.sh) – `pg_dump`, Prüfung, Aufbewahrungsfrist |
| CI/CD (GitHub **und** GitLab) | [`.github/workflows/ci.yml`](.github/workflows/ci.yml), [`.gitlab-ci.yml`](.gitlab-ci.yml) |
| Code-Reviews | [Pull-Request-Checkliste](.github/pull_request_template.md) |
| Dokumentation | Diese README, [`docs/BETRIEB.md`](docs/BETRIEB.md), Kommentare im Code |

## Schnellstart (ca. 15 Minuten)

### Voraussetzungen

- [Docker Desktop](https://www.docker.com/products/docker-desktop/) (Windows/macOS) oder Docker Engine (Linux)
- [Git](https://git-scm.com/downloads)

### 1. Projekt herunterladen

```bash
git clone https://github.com/razzouk-dev/steuerradar.git
cd steuerradar
```

### 2. Einstellungen anlegen

```bash
cp .env.example .env        # Windows PowerShell: Copy-Item .env.example .env
```

Öffne `.env` in einem Editor und ersetze beide `bitte-aendern` durch eigene, lange Zufallswerte.
Ein Token erzeugen: `openssl rand -hex 24` (Linux/macOS) bzw. in PowerShell
`-join ((48..57)+(97..102) | Get-Random -Count 32 | % {[char]$_})`.

### 3. Starten

```bash
docker compose up -d --build
docker compose ps            # alle drei Dienste sollten "running" / "healthy" sein
```

Meldet Docker **„port is already allocated"**, nutzt ein anderes Programm schon Port 8000 oder 5678.
Dann in `.env` z. B. `APP_PORT=8001` und `N8N_PORT=15678` eintragen und erneut `docker compose up -d` ausführen.
Die Adressen unten ändern sich entsprechend.

### 4. Echte Daten importieren

Die letzten 90 Tage BFH-Entscheidungen holen (dauert je nach Menge einige Minuten, weil
jede Entscheidung einzeln und mit Pause geladen wird – wir wollen die Behörden-API nicht überlasten):

```bash
docker exec steuerradar-app python -m steuerradar.importer --tage 90
```

Am Ende siehst du eine Zusammenfassung wie `{"gefunden": 120, "neu": 120, ...}`.

### 5. Ausprobieren

- API-Doku im Browser: <http://localhost:8000/docs>
- Neueste Urteile: <http://localhost:8000/entscheidungen>
- Suche: <http://localhost:8000/entscheidungen?q=Homeoffice>
- Nach Gesetz: <http://localhost:8000/entscheidungen?norm=UStG%20§%204>
- Statistik: <http://localhost:8000/statistik>

## KI-Assistent anbinden (MCP)

**MCP (Model Context Protocol)** ist ein offener Standard, über den KI-Assistenten externe Werkzeuge
nutzen. Der Steuer-Radar-MCP-Server bietet vier Werkzeuge:

| Werkzeug | Zweck |
|---|---|
| `suche_entscheidungen` | Volltextsuche nach Stichwort, Norm und Datum |
| `neueste_entscheidungen` | Zuletzt veröffentlichte Entscheidungen |
| `entscheidung_lesen` | Leitsatz, Tenor und Gründe zu einem Aktenzeichen |
| `datenbank_statistik` | Umfang der Daten, häufigste Normen, letzter Import |

### Claude Desktop

In Claude Desktop unter *Einstellungen → Entwickler → Konfiguration bearbeiten* Folgendes in
`claude_desktop_config.json` eintragen und Claude Desktop neu starten:

```json
{
  "mcpServers": {
    "steuer-radar": {
      "command": "docker",
      "args": ["exec", "-i", "steuerradar-app", "python", "-m", "steuerradar.mcp_server"]
    }
  }
}
```

Danach z. B. fragen: *„Welche BFH-Entscheidungen zu § 9 EStG gibt es seit September? Nenne Aktenzeichen und Links."*

## Automatisierung mit n8n

1. Workflow importieren:
   ```bash
   docker exec steuerradar-n8n n8n import:workflow --input=/workflows/taeglicher-import.json
   ```
2. <http://localhost:5678> öffnen, beim ersten Mal ein lokales Konto anlegen.
3. Workflow **„Steuer-Radar: Täglicher BFH-Import"** öffnen → **Test workflow** klicken.
4. Funktioniert alles: oben rechts auf **Active** schalten. Ab jetzt läuft der Import Mo–Fr um 7:00 Uhr.

**Optional – Benachrichtigung in Microsoft Teams:** In Teams über die App *Workflows* (Power Automate)
einen Ablauf mit dem Auslöser „Webhookanforderung empfangen" anlegen, der in einen Kanal postet.
Die erzeugte URL im Knoten „An Teams senden" eintragen und den Knoten aktivieren.

## PowerShell-Beispiel

```powershell
./scripts/Get-NeueBfhUrteile.ps1 -Suchbegriff "Homeoffice"
./scripts/Get-NeueBfhUrteile.ps1 -Norm "UStG § 4" -CsvPfad .\umsatzsteuer.csv   # öffnet sauber in Excel
```

## Projektstruktur

```
steuerradar/
├── app/                        Python-Anwendung
│   ├── steuerradar/
│   │   ├── ris_client.py       Zugriff auf die Rechtsprechungs-API des Bundes
│   │   ├── importer.py         Import-Logik + Kommandozeile
│   │   ├── db.py               Datenbankzugriff (nur parametrisierte SQL-Abfragen)
│   │   ├── api.py              REST-API (FastAPI)
│   │   ├── mcp_server.py       MCP-Server für KI-Assistenten
│   │   ├── text.py             HTML → Text
│   │   └── config.py           Einstellungen aus Umgebungsvariablen
│   ├── tests/                  19 automatische Tests
│   ├── Dockerfile
│   └── pyproject.toml
├── db/init.sql                 Tabellen + Volltextindex
├── n8n/taeglicher-import.json  n8n-Workflow
├── scripts/                    PowerShell- und Backup-Skript
├── docs/BETRIEB.md             Betrieb, Sicherheit, Backup, Updates
├── docker-compose.yml
├── .github/workflows/ci.yml    GitHub Actions
└── .gitlab-ci.yml              GitLab CI
```

## Tests

Die Tests laufen ohne Internet: Eine **simulierte API** (mit erfundenen Aktenzeichen wie `TEST R 1/25`)
liefert Antworten im Format der echten API. Datenbanktests nutzen eine echte PostgreSQL.

```bash
cd app
pip install -e ".[dev]"
pytest                                   # ohne Datenbank: DB-Tests werden übersprungen
TEST_DATABASE_URL=postgresql://user:pass@localhost:5432/test pytest   # alle Tests
```

In GitHub Actions und GitLab CI laufen automatisch alle Tests mit PostgreSQL sowie der Code-Stil-Check (`ruff`).

## Datenquelle und Lizenz

- **Daten:** [Rechtsinformationsportal des Bundes](https://testphase.rechtsinformationen.bund.de)
  (Bundesministerium der Justiz / DigitalService). Die API ist öffentlich und braucht keinen Schlüssel.
  Sie befindet sich in der **Testphase** – Feldnamen und Adressen können sich noch ändern.
  API-Doku: <https://docs.rechtsinformationen.bund.de>
- Gerichtsentscheidungen sind **amtliche Werke** und nach § 5 UrhG gemeinfrei.
- **Keine Steuerberatung:** Das Tool hilft beim Finden von Entscheidungen. Es ersetzt keine fachliche Prüfung.
- **Code:** MIT-Lizenz, siehe [LICENSE](LICENSE).

## Ideen für Erweiterungen

- Weitere Gerichte (z. B. Finanzgerichte der Länder) – der Import kann das schon: `--gericht "FG Münster"`
- Anmeldung über **Microsoft Entra ID** (SSO) vor der API, z. B. per oauth2-proxy
- KI-Zusammenfassung neuer Urteile direkt im n8n-Workflow
- Betrieb als VM/LXC-Container auf **Proxmox** (siehe [docs/BETRIEB.md](docs/BETRIEB.md))
- Anbindung an **Microsoft Copilot Studio** über den MCP-Server (Streamable-HTTP)
