<#
.SYNOPSIS
    Fragt die Steuer-Radar-API ab und zeigt BFH-Entscheidungen als Tabelle (optional als CSV).

.DESCRIPTION
    Beispiel dafür, wie Windows-Admins die REST-API ohne Zusatzsoftware nutzen können –
    etwa in einer geplanten Aufgabe oder um eine Liste für Kolleginnen in Excel zu öffnen.

.EXAMPLE
    ./Get-NeueBfhUrteile.ps1
    ./Get-NeueBfhUrteile.ps1 -Suchbegriff "Homeoffice" -Anzahl 20
    ./Get-NeueBfhUrteile.ps1 -Norm "UStG § 4" -CsvPfad .\umsatzsteuer.csv
#>
[CmdletBinding()]
param(
    [string] $Suchbegriff,
    [string] $Norm,
    [ValidateRange(1, 50)] [int] $Anzahl = 10,
    [string] $ApiUrl = "http://localhost:8000",
    [string] $CsvPfad
)

$ErrorActionPreference = "Stop"

# Abfrageparameter nur setzen, wenn sie angegeben wurden
$parameter = @{ limit = $Anzahl }
if ($Suchbegriff) { $parameter.q = $Suchbegriff }
if ($Norm)        { $parameter.norm = $Norm }

$query = ($parameter.GetEnumerator() | ForEach-Object {
    "{0}={1}" -f $_.Key, [uri]::EscapeDataString([string]$_.Value)
}) -join "&"

try {
    $ergebnisse = Invoke-RestMethod -Uri "$ApiUrl/entscheidungen?$query" -Method Get
}
catch {
    Write-Error "API nicht erreichbar unter $ApiUrl. Läuft 'docker compose up -d'? Details: $_"
}

$tabelle = $ergebnisse | ForEach-Object {
    [pscustomobject]@{
        Datum        = $_.datum
        Aktenzeichen = ($_.aktenzeichen -join ", ")
        Typ          = $_.dokumenttyp
        Titel        = $_.titelzeile
        Link         = $_.quelle_url
    }
}

if ($CsvPfad) {
    # Semikolon + UTF-8 mit BOM: öffnet sich in deutschem Excel korrekt
    $tabelle | Export-Csv -Path $CsvPfad -Delimiter ";" -Encoding utf8BOM -NoTypeInformation
    Write-Host "$($tabelle.Count) Einträge gespeichert in $CsvPfad" -ForegroundColor Green
}
else {
    $tabelle | Format-Table Datum, Aktenzeichen, Typ, Titel -AutoSize -Wrap
}
