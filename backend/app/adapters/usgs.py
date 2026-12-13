"""Consulta FDSN/GeoJSON USGS; fuente externa claramente identificada.

No es alerta previa al sismo. Un HTTP 200 no implica feed reciente.
Contraste manual sin alertas. USGS_POLL_ENABLED habilita la lectura.
"""
from __future__ import annotations
import asyncio
import math
from datetime import datetime, timedelta, timezone
import httpx
from app.core.config import settings

class UsgsEarthquakeAdapter:
    async def fetch_recent(self, limit: int = 100) -> list[dict]:
        if settings.usgs_query_url != 'https://earthquake.usgs.gov/fdsnws/event/1/query':
            raise ValueError('La URL USGS debe ser el endpoint oficial FDSN fijado')
        now = datetime.now(timezone.utc)
        age = max(1, settings.earthquake_max_age_minutes)
        params = {
            'format': 'geojson',
            'starttime': (now-timedelta(minutes=age+5)).strftime('%Y-%m-%dT%H:%M:%S'),
            'endtime': now.strftime('%Y-%m-%dT%H:%M:%S'),
            'minmagnitude': settings.earthquake_min_magnitude,
            'minlatitude': -5, 'maxlatitude': 15,
            'minlongitude': -85, 'maxlongitude': -65,
            'orderby': 'time', 'limit': max(1,min(limit,100)),
        }
        async with httpx.AsyncClient(timeout=30, follow_redirects=True) as client:
            for attempt in range(3):
                try:
                    response = await client.get(settings.usgs_query_url, params=params)
                    response.raise_for_status()
                    if response.status_code == 204: return []
                    if 'json' not in response.headers.get('content-type', '').lower():
                        raise ValueError('USGS devolvió contenido no JSON')
                    payload = response.json()
                    if not isinstance(payload, dict) or payload.get('type') != 'FeatureCollection' or not isinstance(payload.get('features'), list):
                        raise ValueError('GeoJSON FDSN inesperado')
                    return self.normalize(payload)
                except (httpx.TimeoutException, httpx.ConnectError, httpx.HTTPStatusError) as exc:
                    retryable = not isinstance(exc,httpx.HTTPStatusError) or exc.response.status_code in (429,500,502,503,504)
                    if attempt == 2 or not retryable:
                        raise
                    await asyncio.sleep((attempt+1)*0.5)
        return []

    @staticmethod
    def normalize(payload:dict)->list[dict]:
        out = []
        for feat in payload.get('features',[]):
            if not isinstance(feat,dict):continue
            prop=feat.get('properties') or {}
            coords=(feat.get('geometry') or {}).get('coordinates') or []
            if len(coords)<2: continue
            try:
                lon,lat=float(coords[0]),float(coords[1])
                mag=float(prop['mag'])
                millis=float(prop['time'])
                depth=float(coords[2]) if len(coords)>2 and coords[2] is not None else None
                eventtime=datetime.fromtimestamp(millis/1000,tz=timezone.utc)
            except (ValueError,TypeError,KeyError,OverflowError,OSError):continue
            if depth is not None and not math.isfinite(depth): continue
            if not (all(map(math.isfinite,(lon,lat,mag,millis))) and -85<=lon<=-65 and -5<=lat<=15 and 0<=mag<=10):continue
            ident=feat.get('id')
            if not ident or len(str(ident))>160: continue
            out.append({'external_id':str(ident),'source':'USGS','type':'EARTHQUAKE',
                'latitude':lat,'longitude':lon,'magnitude':mag,'depth_km':depth,
                'starts_at':eventtime,'raw':{'id':str(ident),'mag':mag,'time':int(millis),'place':str(prop.get('place',''))[:160]}})
        return out
