"""Automatic SGC ingestion; external I/O never occupies the API event loop."""
from __future__ import annotations

import asyncio
import json
import logging
import math
import threading
from datetime import timedelta

from sqlalchemy import select, text
from app.adapters.sgc import SgcEarthquakeAdapter
from app.adapters.sgc_recent import SgcRecentAdapter
from app.adapters.sgc_local import SgcLocalFileAdapter, file_age_seconds
from app.core.config import settings
from app.core.database import SessionLocal
from app.models import EmergencyEvent, OfficialSourceSync
from app.services.common import audit
from app.services.events import trigger_checkins
from app.services.timeutils import utcnow, as_utc

logger = logging.getLogger(__name__)
_local_lock = threading.Lock()
_poll_lock = threading.Lock()
_STATUS_ID = "15c13694-6446-4f65-bae5-c23ae26ffac5"
# All replicas use the same transaction-scoped lock; released on rollback/crash.
_SGC_LOCK = 73842071


def update_status(db, *, failure=False, count=0):
    row = db.get(OfficialSourceSync, _STATUS_ID)
    if row is None:
        row = OfficialSourceSync(id=_STATUS_ID, source="SGC")
        db.add(row)
    if row.details != settings.sgc_source:
        row.last_success_at = None
        row.records_count = None
    row.status = "ERROR" if failure else "OK"
    if not failure:
        row.last_success_at = utcnow()
        row.records_count = count
    row.details = settings.sgc_source


def source_status(db, admin=False):
    row = db.get(OfficialSourceSync, _STATUS_ID)
    valid = row is not None and row.details == settings.sgc_source
    last = as_utc(row.last_success_at) if valid and row.last_success_at else None
    if not settings.sgc_poll_enabled:
        state = "PAUSED"
    elif not valid:
        state = "STARTING"
    elif row.status == "ERROR":
        state = "UNAVAILABLE"
    elif settings.sgc_source == "local_file" and (
        (file_age_seconds(settings.sgc_file_path) is None) or
        (file_age_seconds(settings.sgc_file_path) > settings.sgc_file_max_age_minutes * 60)
    ):
        state = "DELAYED"
    elif not last or utcnow() - last > timedelta(seconds=3 * settings.sgc_poll_interval_seconds):
        state = "DELAYED"
    else:
        state = "ACTIVE"
    result = {"source":"SGC", "state":state, "last_success_at":last}
    if admin:
        result.update(source_mode=settings.sgc_source, poll_enabled=settings.sgc_poll_enabled,
                      alerts_enabled=settings.sgc_alerts_enabled if settings.sgc_source == "local_file" else None,
                      last_fetched=row.records_count if valid else None)
    return result


def persist_sgc_items(items: list[dict], actor_id: str | None = None) -> dict:
    """Commit events and their safety checks atomically, preserving prior data."""
    with _local_lock, SessionLocal() as db:
        try:
            if db.bind.dialect.name == 'postgresql':
                db.execute(text('SELECT pg_advisory_xact_lock(:key)'), {'key': _SGC_LOCK})
            created, rejected = [], []
            updated = 0
            for item in items:
                ext, mag, starts = item.get('external_id'), item.get('magnitude'), item.get('starts_at')
                reason = None
                if not ext:
                    reason = 'missing_event_id'
                elif mag is None or not math.isfinite(mag) or mag < settings.earthquake_min_magnitude:
                    reason = 'magnitude_filter'
                elif starts is None:
                    reason = 'missing_event_time'
                elif utcnow() - as_utc(starts) < -timedelta(minutes=5):
                    reason = 'future_event_time'
                elif utcnow() - as_utc(starts) > timedelta(minutes=settings.earthquake_max_age_minutes):
                    reason = 'age_filter'
                elif not (isinstance(item.get('latitude'), (int, float))
                          and isinstance(item.get('longitude'), (int, float))
                          and -90 <= item['latitude'] <= 90 and -180 <= item['longitude'] <= 180):
                    reason = 'invalid_geometry'
                if reason:
                    rejected.append({'external_id': ext, 'reason': reason})
                    continue
                row = db.scalar(select(EmergencyEvent).where(
                    EmergencyEvent.source == 'SGC', EmergencyEvent.external_id == str(ext)))
                is_new = row is None
                if is_new:
                    row = EmergencyEvent(source='SGC', external_id=str(ext), type='EARTHQUAKE',
                                         status='ACTIVE', certainty='OBSERVED', urgency='EXPECTED')
                    db.add(row)
                fields = dict(latitude=item['latitude'], longitude=item['longitude'], magnitude=mag,
                              depth_km=item.get('depth_km'), starts_at=starts,
                              radius_km=settings.earthquake_max_distance_km,
                              raw_payload=json.dumps(item.get('raw', {}), default=str, ensure_ascii=False))
                changed = is_new or any(getattr(row, key) != value for key, value in fields.items() if key != 'starts_at')
                for key, value in fields.items():
                    setattr(row, key, value)
                if not is_new and changed:
                    row.status = 'UPDATED'
                    updated += 1
                db.flush()
                # Also considers users whose first valid checkpoint arrived after ingestion.
                affected = trigger_checkins(db, row)
                if is_new:
                    created.append({'id': row.id, 'affected': len(affected)})
            update_status(db, count=len(items))
            audit(db, actor_id, 'SGC_SYNC', 'source', metadata={
                'created': len(created), 'updated': updated, 'fetched': len(items), 'rejected': len(rejected)})
            db.commit()
            return {'fetched': len(items), 'created': len(created), 'updated': updated,
                    'rejected': rejected, 'events': created}
        except Exception:
            db.rollback()
            raise


def persist_sgc_local_items(items: list[dict], actor_id: str | None = None) -> dict:
    """Guarda catalogo de sismos sin alertas retroactivas.

    Primera carga SIEMPRE informativa. Las posteriores solo activan check-in
    para un evento realmente nuevo, reciente, de agencia SGC, si el operador
    habilito explicitamente SGC_ALERTS_ENABLED=true.
    """
    with _local_lock, SessionLocal() as db:
        try:
            if db.bind.dialect.name == "postgresql":
                db.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": _SGC_LOCK})
            previous = db.get(OfficialSourceSync, _STATUS_ID)
            baseline = (previous is None or previous.details != "local_file"
                        or previous.last_success_at is None)
            created, rejected, updated, alerts = [], [], 0, 0
            now = utcnow()
            for item in items:
                ext, mag, starts = item.get("external_id"), item.get("magnitude"), item.get("starts_at")
                lat, lon = item.get("latitude"), item.get("longitude")
                if (not isinstance(ext, str) or not ext or len(ext) > 160
                    or type(mag) not in (int, float) or not math.isfinite(mag)
                    or starts is None or type(lat) not in (int, float) or type(lon) not in (int, float)
                    or not math.isfinite(lat) or not math.isfinite(lon)
                    or not -90 <= lat <= 90 or not -180 <= lon <= 180):
                    rejected.append({"external_id": ext, "reason": "invalid_event"})
                    continue
                age = now - as_utc(starts)
                if age < -timedelta(minutes=5) or age > timedelta(days=7):
                    rejected.append({"external_id": ext, "reason": "invalid_age"})
                    continue
                row = db.scalar(select(EmergencyEvent).where(
                    EmergencyEvent.source == "SGC", EmergencyEvent.external_id == ext))
                is_new = row is None
                eligible = (is_new and not baseline and settings.sgc_alerts_enabled
                            and item.get("agency") == "SGC"
                            and mag >= settings.earthquake_min_magnitude
                            and timedelta(0) <= age <= timedelta(minutes=settings.earthquake_max_age_minutes))
                if is_new:
                    row = EmergencyEvent(source="SGC", external_id=ext, type="EARTHQUAKE",
                                         status="ACTIVE" if eligible else "CATALOGUED",
                                         certainty="OBSERVED", urgency="EXPECTED")
                    db.add(row)
                fields = dict(latitude=lat, longitude=lon, magnitude=mag,
                              depth_km=item.get("depth_km"), starts_at=as_utc(starts),
                              radius_km=settings.earthquake_max_distance_km,
                              raw_payload=json.dumps(item.get("raw", {}), default=str, ensure_ascii=False))
                changed = not is_new and any(getattr(row, key) != value for key, value in fields.items()
                                             if key != "starts_at")
                for key, value in fields.items():
                    setattr(row, key, value)
                if is_new:
                    created.append(ext)
                elif changed:
                    updated += 1
                db.flush()
                if eligible:
                    trigger_checkins(db, row)
                    alerts += 1  # Eventos evaluados; no necesariamente usuarios notificados.
            update_status(db, count=len(items))
            audit(db, actor_id, "SGC_FILE_SYNC", "source", metadata={
                "created": len(created), "updated": updated, "fetched": len(items),
                "alerts_evaluated": alerts, "baseline": baseline, "rejected": len(rejected)})
            db.commit()
            return {"fetched": len(items), "created": len(created), "updated": updated,
                    "alerts_evaluated": alerts, "baseline": baseline, "rejected": rejected,
                    "events": []}  # No exponer IDs de usuario en este resultado.
        except Exception:
            db.rollback()
            raise


def record_failure(exc: Exception) -> None:
    with _local_lock, SessionLocal() as db:
        if db.get_bind().dialect.name == 'postgresql':
            db.execute(text('SELECT pg_advisory_xact_lock(:key)'), {'key': _SGC_LOCK})
        update_status(db, failure=True)
        db.commit()


async def sync_sgc_once(actor_id: str | None = None) -> dict:
    if not _poll_lock.acquire(blocking=False):
        return {"skipped": True, "fetched": 0, "created": 0, "updated": 0, "rejected": [], "events": []}
    try:
        if not settings.celery_enabled:
            return await _sync(actor_id)
        from redis.asyncio import Redis
        from redis.exceptions import LockNotOwnedError
        async with Redis.from_url(settings.redis_url, socket_connect_timeout=3, socket_timeout=3) as redis:
            lock = redis.lock('withyou:sgc:poll', timeout=120)
            if not await lock.acquire(blocking=False):
                return {"skipped": True, "fetched": 0, "created": 0, "updated": 0, "rejected": [], "events": []}
            try:
                return await _sync(actor_id)
            finally:
                try:
                    await lock.release()
                except LockNotOwnedError:
                    logger.warning("SGC synchronization lock expired")
    finally:
        _poll_lock.release()


async def _sync(actor_id: str | None) -> dict:
    try:
        if settings.sgc_source == "local_file":
            items = await SgcLocalFileAdapter().fetch_recent(5000)
            return await asyncio.to_thread(persist_sgc_local_items, items, actor_id)
        adapter = SgcEarthquakeAdapter() if settings.sgc_source == "arcgis" else SgcRecentAdapter()
        items = await adapter.fetch_recent(100)
        return await asyncio.to_thread(persist_sgc_items, items, actor_id)
    except Exception as exc:
        logger.exception('SGC synchronization failed; existing events remain available')
        try:
            await asyncio.to_thread(record_failure, exc)
        except Exception:
            logger.exception('Could not record SGC synchronization failure')
        raise


async def sgc_poll_loop() -> None:
    while True:
        try:
            await sync_sgc_once()
        except Exception:
            # Failure is persisted above; the next poll retries without stopping the API.
            logger.warning('SGC poll deferred until the next interval')
        await asyncio.sleep(max(5, getattr(settings, 'sgc_poll_interval_seconds', 30)))
