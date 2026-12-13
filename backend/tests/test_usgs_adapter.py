import asyncio
from datetime import datetime, timezone
import httpx
from app.adapters.usgs import UsgsEarthquakeAdapter
from app.services.timeutils import utcnow
from conftest import auth, login, register


def test_usgs_geojson_normalizes_only_valid_colombia_events():
    ms=int(utcnow().timestamp()*1000)
    data={'type':'FeatureCollection','features':[
      {'id':'us-1','properties':{'mag':5.7,'time':ms,'place':'Colombia'},'geometry':{'coordinates':[-74.0,5.0,20]}},
      {'id':'us-2','properties':{'mag':5.8,'time':ms},'geometry':{'coordinates':[-170,50,20]}},
      {'id':'us-3','properties':{'mag':None,'time':ms},'geometry':{'coordinates':[-74,5]}},
    ]}
    rows=UsgsEarthquakeAdapter.normalize(data)
    assert len(rows)==1 and rows[0]['source']=='USGS' and rows[0]['external_id']=='us-1'


def test_usgs_fdsn_request_is_time_and_geo_filtered(monkeypatch):
    original=httpx.AsyncClient
    def respond(request):
        assert request.url.params['format']=='geojson'
        assert request.url.params['minlatitude']=='-5'
        assert request.url.params['minmagnitude']
        return httpx.Response(200,json={'type':'FeatureCollection','features':[]})
    monkeypatch.setattr('app.adapters.usgs.httpx.AsyncClient',
        lambda *args,**kwargs: original(transport=httpx.MockTransport(respond),**kwargs))
    assert asyncio.run(UsgsEarthquakeAdapter().fetch_recent())==[]


def test_usgs_unconfigured_never_triggers_live_ingestion(client):
    register(client,'Test','usgs@example.com')
    tok=login(client,'usgs@example.com')['access_token']
    r=client.get('/api/v1/official/usgs/status',headers=auth(tok))
    assert r.status_code==200 and not r.json()['enabled']
    r=client.post('/api/v1/events/sync/usgs',headers=auth(tok))
    assert r.status_code in (403, 409)


def test_admin_comparison_never_generates_checkins(client,db,monkeypatch):
    from app.models import User,EmergencyEvent
    from app.core.config import settings
    from dataclasses import replace
    from app.api.routes import events
    u=register(client,"Analista","analista@example.com")
    db.get(User,u["id"]).role="ADMIN"
    db.commit()
    h=auth(login(client,"analista@example.com")["access_token"])
    assert client.post('/api/v1/events/sync/usgs',headers=h).status_code==409
    monkeypatch.setattr(events,'settings',replace(settings,usgs_poll_enabled=True))
    async def feed(self):
        return [{"external_id":"us-01","raw":{},"magnitude":6.8}]
    monkeypatch.setattr(UsgsEarthquakeAdapter,'fetch_recent',feed)
    result=client.post('/api/v1/events/sync/usgs',headers=h).json()
    assert result["fetched"]==1 and result["created"]==0 and 'raw' not in result["events"][0]
    assert db.query(EmergencyEvent).count()==0
