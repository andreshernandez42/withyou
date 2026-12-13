"""Lectura del feed publico SGC previamente descargado por el operador.

No realiza solicitudes externas ni crea alertas. El feed de SGC usa en sus
archivos summary el orden [LATITUD, LONGITUD, PROFUNDIDAD], a diferencia del
orden GeoJSON habitual. Se verifica la estructura sin adivinar coordenadas.
"""
from __future__ import annotations

import asyncio
import json
import math
from datetime import datetime, timedelta, timezone
from pathlib import Path

from app.core.config import settings
from app.services.timeutils import utcnow

MAX_BYTES = 12 * 1024 * 1024
MAX_FEATURES = 5000
MAX_CATALOG_DAYS = 7


def parse_utc(value: str) -> datetime:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Fecha del evento ausente")
    dt = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    if dt.tzinfo is None:
        # Contrato observado: properties.utcTime es UTC incluso sin sufijo Z.
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def normalize(payload: dict, now: datetime | None = None) -> list[dict]:
    """Valida el feed; preserva la agencia que origino cada evento."""
    if not isinstance(payload, dict) or payload.get("type") != "FeatureCollection":
        raise ValueError("El archivo SGC no es FeatureCollection")
    features = payload.get("features")
    if not isinstance(features, list) or len(features) > MAX_FEATURES:
        raise ValueError("Cantidad de eventos SGC invalida")
    now = now or utcnow()
    records, ids = [], set()
    for item in features:
        if not isinstance(item, dict):
            continue
        props = item.get("properties")
        geo = item.get("geometry")
        if not isinstance(props, dict) or not isinstance(geo, dict):
            continue
        if props.get("type") != "earthquake" or geo.get("type") != "Point":
            continue
        try:
            ident = item["id"]
            if not isinstance(ident, str) or not (1 <= len(ident) <= 160):
                continue
            if ident in ids:
                continue
            coords = geo["coordinates"]
            if not isinstance(coords, list) or len(coords) < 2:
                continue
            lat, lon = coords[0], coords[1]  # SGC summary: lat, lon, depth.
            mag = props["mag"]
            if not all(type(x) in (int, float) and math.isfinite(x) for x in (lat, lon, mag)):
                continue
            if not (-90 <= lat <= 90 and -180 <= lon <= 180 and -2 <= mag <= 10):
                continue
            occurred = parse_utc(props["utcTime"])
            if occurred > now + timedelta(minutes=5) or occurred < now - timedelta(days=MAX_CATALOG_DAYS):
                continue
            depth = coords[2] if len(coords) > 2 else None
            if type(depth) not in (int, float) or not math.isfinite(depth) or not 0 <= depth <= 900:
                depth = None
            agency = props.get("agency")
            if not isinstance(agency, str) or len(agency) > 40:
                agency = "NO_IDENTIFICADA"
            ids.add(ident)
            records.append({
                "external_id": ident,
                "source": "SGC",  # Canal distribuidor, no equivale a la agencia original.
                "agency": agency,
                "type": "EARTHQUAKE",
                "latitude": float(lat), "longitude": float(lon),
                "magnitude": float(mag), "depth_km": depth,
                "starts_at": occurred, "raw": item,
            })
        except (KeyError, ValueError, TypeError, OverflowError):
            continue
    if features and not records:
        raise ValueError("La coleccion SGC no contiene eventos interpretables y recientes")
    return sorted(records, key=lambda r: r["starts_at"], reverse=True)


def file_age_seconds(path: str) -> float | None:
    try:
        import time
        return max(0.0, time.time() - Path(path).stat().st_mtime)
    except OSError:
        return None


def load_local_feed(path: str | None = None, now: datetime | None = None) -> list[dict]:
    p = Path(path or settings.sgc_file_path)
    if not p.is_file() or not p.stat().st_size or p.stat().st_size > MAX_BYTES:
        raise ValueError("Feed SGC local no disponible o demasiado grande")
    age = file_age_seconds(str(p))
    if age is None or age > settings.sgc_file_max_age_minutes * 60:
        raise ValueError("Feed SGC local desactualizado; actualizar descarga en Windows")
    try:
        payload = json.loads(p.read_text(encoding="utf-8-sig"))
    except (UnicodeError, OSError, ValueError) as exc:
        raise ValueError("Feed SGC local no es un JSON valido") from exc
    return normalize(payload, now=now)


class SgcLocalFileAdapter:
    async def fetch_recent(self, limit: int = 5000) -> list[dict]:
        # La lista completa permite cargar el historial. El limite no debe
        # eliminar eventos silenciosamente ni usarse como umbral de alerta.
        return await asyncio.to_thread(load_local_feed)
