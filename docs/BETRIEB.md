# Betriebshandbuch

Wie man Steuer-Radar auf einem Linux-Server dauerhaft und sicher betreibt.

## 1. Server vorbereiten (z. B. Proxmox-VM)

Empfehlung für eine kleine Umgebung:

| Ressource | Wert |
|---|---|
| Betriebssystem | Debian 12 oder Ubuntu 24.04 LTS |
| CPU / RAM | 2 vCPU / 4 GB |
| Festplatte | 20 GB (die Datenbank selbst bleibt klein, weil nur Text gespeichert wird) |

Unter Proxmox ist eine **VM** am einfachsten. Ein LXC-Container geht auch, braucht für Docker aber
die Optionen `nesting=1` und `keyctl=1`.

```bash
# Docker installieren (offizielles Skript)
curl -fsSL https://get.docker.com | sh
sudo usermod -aG docker $USER     # danach einmal ab- und wieder anmelden

# Projekt ablegen
sudo mkdir -p /opt/steuerradar && sudo chown $USER /opt/steuerradar
git clone https://github.com/DEIN-GITHUB-NAME/steuerradar.git /opt/steuerradar
cd /opt/steuerradar && cp .env.example .env && nano .env
docker compose up -d --build
```

Durch `restart: unless-stopped` starten alle Dienste nach einem Neustart des Servers automatisch.

## 2. Sicherheit

- **Ports:** App (8000) und n8n (5678) lauschen nur auf `127.0.0.1`. Die Datenbank hat gar keinen
  Port nach außen. Zugriff von anderen Rechnern nur über einen Reverse Proxy mit HTTPS
  (z. B. Caddy oder Traefik), idealerweise mit Anmeldung über Entra ID.
- **Geheimnisse** stehen nur in `.env` (nicht im Git). Rechte einschränken: `chmod 600 .env`.
- **Import-Endpunkt** ist mit einem Token geschützt (Vergleich mit `secrets.compare_digest`
  gegen Timing-Angriffe). Lesende Endpunkte sind offen, weil die Daten öffentlich sind.
- **SQL-Injection:** Alle Abfragen nutzen Parameter, keine String-Verkettung (siehe `db.py`).
- Der App-Container läuft als **normaler Benutzer**, nicht als root.

## 3. Backup und Wiederherstellung

```bash
./scripts/backup.sh                     # legt backups/steuerradar_<datum>.sql.gz an
```

Täglich automatisch per `crontab -e`:

```
15 2 * * * cd /opt/steuerradar && ./scripts/backup.sh >> backups/backup.log 2>&1
```

Das Skript prüft, ob die Sicherung Inhalt hat, und löscht Sicherungen älter als 14 Tage.
Für echte Ausfallsicherheit den Ordner `backups/` zusätzlich auf ein anderes System kopieren
(z. B. Proxmox Backup Server, NAS oder Cloud-Speicher) – **ein Backup auf demselben Server schützt
nicht vor Hardwareausfall.**

Wiederherstellen (testweise regelmäßig üben!):

```bash
gunzip -c backups/steuerradar_2026-12-13_0215.sql.gz | docker exec -i steuerradar-db psql -U steuerradar steuerradar
```

Da alle Daten aus einer öffentlichen Quelle stammen, lässt sich die Datenbank im Notfall auch
komplett neu importieren: `docker exec steuerradar-app python -m steuerradar.importer --seit 2020-01-01 --max 10000`.

## 4. Überwachung

Jeder Importlauf wird in der Tabelle `importlaeufe` protokolliert:

```bash
docker exec steuerradar-db psql -U steuerradar -c \
  "SELECT gestartet_am, gefunden, neu, fehler FROM importlaeufe ORDER BY id DESC LIMIT 10;"
```

Weitere Prüfpunkte:

- `GET /health` – App und Datenbank erreichbar (eignet sich für Uptime-Kuma o. Ä.)
- `GET /statistik` – Datum des letzten Imports
- n8n zeigt unter *Executions* jeden Lauf mit Erfolg/Fehler

## 5. Updates

```bash
cd /opt/steuerradar
./scripts/backup.sh               # vorher sichern
git pull
docker compose pull               # neue Images für PostgreSQL und n8n
docker compose up -d --build
```

Für den produktiven Betrieb sollte das n8n-Image auf eine feste Version gesetzt werden
(statt `latest`), damit Updates bewusst und getestet passieren.

## 6. Fehlerbehebung

| Problem | Lösung |
|---|---|
| `docker compose up` meldet „POSTGRES_PASSWORD" | `.env` fehlt oder ist leer – siehe Schnellstart Schritt 2 |
| Import meldet viele HTTP-429 | Die API bremst. Der Client wartet automatisch; ggf. `--max` verkleinern |
| n8n: „Unauthorized" beim Import | `API_TOKEN` in `.env` geändert? Dann `docker compose up -d` neu ausführen |
| Claude Desktop zeigt keine Werkzeuge | Läuft `steuerradar-app`? (`docker compose ps`) Danach Claude Desktop neu starten |
