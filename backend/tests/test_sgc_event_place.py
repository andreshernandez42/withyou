"""Verifica lugar, distancia personal y mensajes sin salida a servicios externos."""
import json
from dataclasses import replace
from datetime import timedelta

from sqlalchemy import select

from app.adapters import sgc_local
from app.core.config import settings
from app.models import Notification, SafetyStatus
from app.services import sgc_sync
from app.services.timeutils import utcnow
from conftest import register, login, auth


def _feature(ident, when, *, place="Los Santos, Santander, Colombia", lat=6.72, lon=-73.12):
    return {"type": "Feature", "id": ident,
            "properties": {"agency": "SGC", "type": "earthquake", "mag": 5.2,
                           "utcTime": when.strftime("%Y-%m-%d %H:%M"), "place": place},
            "geometry": {"type": "Point", "coordinates": [lat, lon, 17.0]}}


def test_events_and_sgc_catalog_expose_place_source_and_user_distance(client, monkeypatch):
    register(client, 'Prueba', 'lugar@example.com')
    headers = auth(login(client, 'lugar@example.com')['access_token'])
    cp = client.post('/api/v1/checkpoints', headers=headers,
                     json={'latitude': 6.72, 'longitude': -73.12})
    assert cp.status_code == 201, cp.text
    monkeypatch.setattr(sgc_sync, 'settings', replace(sgc_sync.settings,
        sgc_source='local_file', sgc_alerts_enabled=False))
    now = utcnow().replace(second=0, microsecond=0)
    records = sgc_local.normalize({'type':'FeatureCollection','features':[
        _feature('PLACE-1', now)]}, now=now)
    assert sgc_sync.persist_sgc_local_items(records)['created'] == 1
    r = client.get('/api/v1/events', headers=headers)
    assert r.status_code == 200
    item = r.json()[0]
    assert item['place'] == 'Los Santos, Santander, Colombia'
    assert item['agency'] == 'SGC'
    assert item['uses_recent_location'] is True
    assert item['distance_from_me_km'] == 0.0
    assert item['within_configured_radius'] is True
    catalog = client.get('/api/v1/official/sgc/recent', headers=headers)
    assert catalog.status_code == 200
    assert catalog.json()['events'][0]['place'] == item['place']
    assert catalog.json()['events'][0]['distance_from_me_km'] == 0.0


def test_sgc_checkin_notification_mentions_epicenter_and_distance(client, db, monkeypatch):
    register(client, 'Prueba2', 'distancia@example.com')
    headers = auth(login(client, 'distancia@example.com')['access_token'])
    assert client.post('/api/v1/checkpoints', headers=headers,
                       json={'latitude': 6.72, 'longitude': -73.12}).status_code == 201
    monkeypatch.setattr(sgc_sync, 'settings', replace(sgc_sync.settings,
        sgc_source='local_file', sgc_alerts_enabled=True))
    now = utcnow().replace(second=0, microsecond=0)
    def items(uid):
        return sgc_local.normalize({'type':'FeatureCollection','features':[_feature(uid, now)]}, now=now)
    assert sgc_sync.persist_sgc_local_items(items('BASELINE'))['alerts_evaluated'] == 0
    assert sgc_sync.persist_sgc_local_items(items('NEW-PLACE'))['alerts_evaluated'] == 1
    note = db.scalar(select(Notification).where(Notification.type == 'SAFETY_CHECK'))
    assert note is not None
    assert 'Los Santos, Santander, Colombia' in note.body
    assert '5.2' in note.body
    assert '0.0 km' in note.body
    assert json.loads(note.metadata_json)['place'] == 'Los Santos, Santander, Colombia'
    assert db.scalar(select(SafetyStatus).where(SafetyStatus.event_id.is_not(None))) is not None


def test_no_location_yields_null_distance(client, monkeypatch):
    register(client, 'Prueba3', 'nolocation@example.com')
    headers = auth(login(client, 'nolocation@example.com')['access_token'])
    monkeypatch.setattr(sgc_sync, 'settings', replace(sgc_sync.settings,
        sgc_source='local_file', sgc_alerts_enabled=False))
    now = utcnow().replace(second=0, microsecond=0)
    records = sgc_local.normalize({'type':'FeatureCollection','features':[
        _feature('PLACE-NO-LOCATION', now, place='Región fronteriza Colombia-Ecuador')]}, now=now)
    sgc_sync.persist_sgc_local_items(records)
    r = client.get('/api/v1/events', headers=headers)
    assert r.status_code == 200
    event = r.json()[0]
    assert event['place'] == 'Región fronteriza Colombia-Ecuador'
    assert event['distance_from_me_km'] is None
    assert event['within_configured_radius'] is None
    assert event['uses_recent_location'] is False
