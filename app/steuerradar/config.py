"""Einstellungen kommen aus Umgebungsvariablen (siehe .env.example).

So stehen keine Passwörter im Code – wichtig, weil das Repo öffentlich auf GitHub liegt.
"""

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Einstellungen:
    database_url: str
    ris_api_basis_url: str
    standard_gericht: str
    api_token: str | None


def lade_einstellungen() -> Einstellungen:
    return Einstellungen(
        database_url=os.environ.get("DATABASE_URL", "postgresql://steuerradar:steuerradar@localhost:5432/steuerradar"),
        ris_api_basis_url=os.environ.get("RIS_API_BASIS_URL", "https://testphase.rechtsinformationen.bund.de").rstrip(
            "/"
        ),
        standard_gericht=os.environ.get("STANDARD_GERICHT", "BFH"),
        api_token=os.environ.get("API_TOKEN") or None,
    )
