FROM python:3.12-slim

# Nicht als root laufen (Sicherheits-Grundregel)
RUN useradd --create-home --uid 1000 radar
WORKDIR /app

COPY pyproject.toml ./
COPY steuerradar ./steuerradar
RUN pip install --no-cache-dir .

USER radar
EXPOSE 8000
CMD ["uvicorn", "steuerradar.api:app", "--host", "0.0.0.0", "--port", "8000"]
