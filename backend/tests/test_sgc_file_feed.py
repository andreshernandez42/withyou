"""Pruebas locales; sin acceder a SGC, sin alertas reales."""
import json
from dataclasses import replace
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select, func

from app.adapters import sgc_local
from app.models import EmergencyEvent, SafetyStatus
from app.services import sgc_sync
from app.services.timeutils import utcnow
from conftest import register, login, auth


def feature(ident, when, *, mag=5.2, agency="SGC", lat=4.7, lon=-74.1):
    return {"type": "Feature", "id": ident,
            "properties": {"agency": agency, "type": "earthquake", "mag": mag,
                           "utcTime": when.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M"),
                           "place": "Colombia"},
            "geometry": {"type": "Point", "coordinates": [lat, lon, 19.0]}}


def test_local_feed_coordinates_and_utc_and_agency():
    when = datetime(2026, 12, 13, 2, 36, tzinfo=timezone.utc)
    payload = {"type": "FeatureCollection", "features": [
        feature('SGC-123', when, lat=3.86, lon=-75.62),
        feature('USGS-234', when, agency='USGS'),
        feature('SGC-123', when)]}
    rows = sgc_local.normalize(payload, now=when+timedelta(minutes=10))
    assert len(rows) == 2
    assert rows[0]['latitude'] in (3.86, 4.7)
    assert next(r for r in rows if r['external_id'] == 'SGC-123')['longitude'] == -75.62
    assert next(r for r in rows if r['external_id'] == 'SGC-123')['starts_at'] == when
    assert next(r for r in rows if r['external_id'] == 'USGS-234')['agency'] == 'USGS'


def test_file_reader_rejects_stale_and_bad_json(monkeypatch, tmp_path):
    path = tmp_path / 'feed.json'
    now = utcnow()
    path.write_text(json.dumps({'type':'FeatureCollection', 'features': [feature('sgc', now)]}), encoding='utf-8')
    monkeypatch.setattr(sgc_local, 'settings', replace(sgc_local.settings, sgc_file_max_age_minutes=60))
    assert len(sgc_local.load_local_feed(str(path), now=now)) == 1
    path.write_text('{bad', encoding='utf-8')
    with pytest.raises(ValueError, match='JSON valido'):
        sgc_local.load_local_feed(str(path), now=now)
    path.write_text(json.dumps({'type':'FeatureCollection', 'features': []}), encoding='utf-8')
    monkeypatch.setattr(sgc_local, 'file_age_seconds', lambda _: 999999)
    with pytest.raises(ValueError, match='desactualizado'):
        sgc_local.load_local_feed(str(path), now=now)


def test_baseline_and_repeat_never_trigger_checkins(client, db, monkeypatch):
    register(client,'Cercano','sgc-file@example.com')
    headers=auth(login(client,'sgc-file@example.com')['access_token'])
    assert client.post('/api/v1/checkpoints', headers=headers,
                       json={'latitude':4.7,'longitude':-74.1}).status_code == 201
    monkeypatch.setattr(sgc_sync, 'settings', replace(sgc_sync.settings,
        sgc_source='local_file', sgc_alerts_enabled=True))
    now=utcnow().replace(second=0, microsecond=0)
    items=sgc_local.normalize({'type':'FeatureCollection','features':[
        feature('baseline-near', now, mag=6.1)]}, now=now+timedelta(minutes=1))
    first=sgc_sync.persist_sgc_local_items(items)
    assert first['baseline'] is True and first['created'] == 1 and first['alerts_evaluated'] == 0
    assert sgc_sync.persist_sgc_local_items(items)['created'] == 0
    assert db.scalar(select(func.count(SafetyStatus.id))) == 0
    assert db.scalar(select(EmergencyEvent).where(EmergencyEvent.external_id=='baseline-near')).status == 'CATALOGUED'


def test_subsequent_fresh_event_generates_only_explicit_sgc_checks(client, db, monkeypatch):
    register(client,'Cercano','sgc-safety@example.com')
    headers=auth(login(client,'sgc-safety@example.com')['access_token'])
    assert client.post('/api/v1/checkpoints', headers=headers,
                       json={'latitude':4.7,'longitude':-74.1}).status_code == 201
    monkeypatch.setattr(sgc_sync, 'settings', replace(sgc_sync.settings,
        sgc_source='local_file', sgc_alerts_enabled=True))
    now=utcnow().replace(second=0, microsecond=0)
    def items(ident, agency='SGC', magnitude=5.3, when=now):
        return sgc_local.normalize({'type':'FeatureCollection','features':[
            feature(ident, when, mag=magnitude, agency=agency)]}, now=now+timedelta(minutes=1))
    sgc_sync.persist_sgc_local_items(items('baseline-1'))
    assert sgc_sync.persist_sgc_local_items(items('new-usgs','USGS'))['alerts_evaluated'] == 0
    assert sgc_sync.persist_sgc_local_items(items('new-small','SGC',2.2))['alerts_evaluated'] == 0
    observed=sgc_sync.persist_sgc_local_items(items('new-sgc'))
    assert observed['alerts_evaluated'] == 1 and observed['created'] == 1
    assert db.scalar(select(func.count(SafetyStatus.id))) == 1
    assert sgc_sync.persist_sgc_local_items(items('new-sgc'))['alerts_evaluated'] == 0
    assert db.scalar(select(func.count(SafetyStatus.id))) == 1


def test_catalog_endpoint_returns_agency_and_no_auth(client, db, monkeypatch):
    monkeypatch.setattr(sgc_sync, 'settings', replace(sgc_sync.settings,
        sgc_source='local_file', sgc_alerts_enabled=False))
    when=utcnow().replace(second=0, microsecond=0)
    payload={'type':'FeatureCollection','features':[feature('catalogue-1',when,agency='USGS')]}
    sgc_sync.persist_sgc_local_items(sgc_local.normalize(payload, now=when))
    assert client.get('/api/v1/official/sgc/recent').status_code == 401
    register(client,'Consulta','sgc-catalog@example.com')
    headers=auth(login(client,'sgc-catalog@example.com')['access_token'])
    r=client.get('/api/v1/official/sgc/recent', headers=headers)
    assert r.status_code == 200
    event=r.json()['events'][0]
    assert event['agency'] == 'USGS' and event['status'] == 'CATALOGUED'
