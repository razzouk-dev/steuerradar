#!/usr/bin/env bash
# Sichert die Datenbank als komprimierten SQL-Dump und löscht alte Sicherungen.
#
# Aufruf:            ./scripts/backup.sh
# Täglich per cron:  15 2 * * * cd /opt/steuerradar && ./scripts/backup.sh >> backups/backup.log 2>&1
# Wiederherstellen:  gunzip -c backups/<datei>.sql.gz | docker exec -i steuerradar-db psql -U steuerradar steuerradar

set -euo pipefail

ZIEL="${BACKUP_ZIEL:-./backups}"
AUFBEWAHREN_TAGE="${AUFBEWAHREN_TAGE:-14}"
CONTAINER="steuerradar-db"
DATEI="$ZIEL/steuerradar_$(date +%Y-%m-%d_%H%M).sql.gz"

mkdir -p "$ZIEL"

# pg_dump läuft im Container; Benutzer und DB-Name kommen aus dessen Umgebung
docker exec "$CONTAINER" sh -c 'pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB"' | gzip > "$DATEI"

# Plausibilitätsprüfung: eine leere Sicherung ist keine Sicherung
if [ ! -s "$DATEI" ] || ! gunzip -c "$DATEI" | grep -q "CREATE TABLE"; then
    echo "$(date -Is) FEHLER: Sicherung $DATEI ist leer oder unvollständig" >&2
    exit 1
fi

find "$ZIEL" -name 'steuerradar_*.sql.gz' -mtime +"$AUFBEWAHREN_TAGE" -delete
echo "$(date -Is) OK: $DATEI ($(du -h "$DATEI" | cut -f1))"
