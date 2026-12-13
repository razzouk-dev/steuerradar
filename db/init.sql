-- =====================================================================
-- Steuer-Radar: Datenbankschema
-- Wird beim ersten Start des PostgreSQL-Containers automatisch ausgeführt
-- (alles in /docker-entrypoint-initdb.d/ läuft genau einmal).
-- =====================================================================

-- Eine Zeile pro Gerichtsentscheidung.
CREATE TABLE IF NOT EXISTS entscheidungen (
    dokumentnummer   TEXT PRIMARY KEY,          -- z. B. "STRE202550123" (eindeutige ID der API)
    ecli             TEXT,                      -- Europäische Urteils-ID
    gericht          TEXT NOT NULL,             -- z. B. "BFH"
    spruchkoerper    TEXT,                      -- z. B. "6. Senat"
    dokumenttyp      TEXT,                      -- Urteil, Beschluss, ...
    datum            DATE,                      -- Entscheidungsdatum
    aktenzeichen     TEXT[] NOT NULL DEFAULT '{}',
    titelzeile       TEXT,
    leitsatz         TEXT,
    tenor            TEXT,
    gruende          TEXT,                      -- Gründe bzw. Entscheidungsgründe
    normen           TEXT[] NOT NULL DEFAULT '{}',   -- Normenkette, z. B. "EStG § 9"
    schlagwoerter    TEXT[] NOT NULL DEFAULT '{}',
    quelle_url       TEXT NOT NULL,             -- Link zur Originalquelle
    importiert_am    TIMESTAMPTZ NOT NULL DEFAULT now(),
    aktualisiert_am  TIMESTAMPTZ NOT NULL DEFAULT now(),

    -- Deutsche Volltextsuche. Die Spalte wird von PostgreSQL selbst berechnet.
    -- Gewichtung: Titel/Leitsatz (A) zählen mehr als Normen (B) und Gründe (C).
    suchtext tsvector GENERATED ALWAYS AS (
        setweight(to_tsvector('german', coalesce(titelzeile, '')), 'A') ||
        setweight(to_tsvector('german', coalesce(leitsatz, '')), 'A') ||
        setweight(to_tsvector('german', coalesce(tenor, '')), 'B') ||
        setweight(to_tsvector('german', coalesce(gruende, '')), 'C')
    ) STORED
);

CREATE INDEX IF NOT EXISTS idx_entscheidungen_suchtext ON entscheidungen USING GIN (suchtext);
CREATE INDEX IF NOT EXISTS idx_entscheidungen_datum    ON entscheidungen (datum DESC);
CREATE INDEX IF NOT EXISTS idx_entscheidungen_normen   ON entscheidungen USING GIN (normen);

-- Protokoll jedes Importlaufs (Nachvollziehbarkeit / Monitoring).
CREATE TABLE IF NOT EXISTS importlaeufe (
    id            BIGSERIAL PRIMARY KEY,
    gestartet_am  TIMESTAMPTZ NOT NULL DEFAULT now(),
    beendet_am    TIMESTAMPTZ,
    gericht       TEXT NOT NULL,
    seit          DATE,
    gefunden      INTEGER NOT NULL DEFAULT 0,
    neu           INTEGER NOT NULL DEFAULT 0,
    aktualisiert  INTEGER NOT NULL DEFAULT 0,
    fehler        TEXT
);
