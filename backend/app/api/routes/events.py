import json
import math
from fastapi import APIRouter,Depends,HTTPException,Query
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.core.config import settings
from app.core.database import get_db
from app.core.dependencies import current_user,require_roles
from app.models import User,EmergencyEvent
from app.schemas.api import TestEventIn
from app.services.common import audit
from app.services.events import trigger_checkins, event_information
from app.services.common import haversine_km
from app.services.vault import latest_checkpoint
from app.core.security import decrypt_json
from app.services.timeutils import as_utc
from app.services.timeutils import utcnow

router=APIRouter(tags=["events"])

def _viewer_location(db: Session, user_id: str) -> tuple[float, float] | None:
    """Solo usa la ultima ubicacion del propio usuario, si es reciente.

    No exige permiso para leer ubicaciones de otros usuarios ni expone sus datos.
    """
    cp = latest_checkpoint(db, user_id)
    if cp is None:
        return None
    age_seconds = (utcnow() - as_utc(cp.created_at)).total_seconds()
    if not -300 <= age_seconds <= settings.earthquake_checkpoint_max_age_minutes * 60:
        return None
    location = decrypt_json(cp.encrypted_location)
    if not isinstance(location, dict):
        return None
    lat, lon = location.get("lat"), location.get("lon")
    if (type(lat) not in (int, float) or type(lon) not in (int, float)
            or not math.isfinite(lat) or not math.isfinite(lon)
            or not -90 <= lat <= 90 or not -180 <= lon <= 180):
        return None
    return float(lat), float(lon)


def event_out(r: EmergencyEvent, viewer_location: tuple[float, float] | None = None) -> dict:
    info = event_information(r)
    distance = None
    within_radius = None
    if (viewer_location is not None and r.latitude is not None and r.longitude is not None
            and math.isfinite(r.latitude) and math.isfinite(r.longitude)):
        raw_distance = haversine_km(viewer_location[0], viewer_location[1],
                                    r.latitude, r.longitude)
        distance = round(raw_distance, 1)
        radius = r.radius_km or settings.earthquake_max_distance_km
        within_radius = raw_distance <= radius
    return {"id": r.id, "external_id": r.external_id, "source": r.source,
            "type": r.type, "status": r.status, "severity": r.severity,
            "certainty": r.certainty, "urgency": r.urgency,
            "latitude": r.latitude, "longitude": r.longitude,
            "radius_km": r.radius_km, "magnitude": r.magnitude,
            "depth_km": r.depth_km, "is_test": r.is_test,
            "starts_at": r.starts_at, "ends_at": r.ends_at,
            "received_at": r.received_at,
            # El texto proviene del SGC y puede ser region, no ciudad exacta.
            "place": info["place"], "agency": info["agency"],
            # Distancia del propio usuario al epicentro, no intensidad estimada.
            "distance_from_me_km": distance,
            "within_configured_radius": within_radius,
            "uses_recent_location": viewer_location is not None}

@router.post('/test/emergency-events',status_code=201)
def create_test_event(payload:TestEventIn,user:User=Depends(require_roles('ADMIN')),db:Session=Depends(get_db)):
    if not settings.allow_test_endpoints: raise HTTPException(404,'Endpoints de prueba deshabilitados')
    source=payload.source if payload.source.upper().startswith('TEST') else f'TEST-{payload.source}'
    row=EmergencyEvent(**payload.model_dump(exclude={'source','starts_at','external_id'}),source=source,is_test=True,
                       starts_at=payload.starts_at or utcnow(),external_id=payload.external_id or f'test-{utcnow().timestamp()}',
                       raw_payload=json.dumps(payload.model_dump(),default=str,ensure_ascii=False))
    db.add(row);db.flush();affected=trigger_checkins(db,row);audit(db,user.id,'TEST_EVENT_CREATE','event',row.id,metadata={"affected":affected});db.commit()
    return {"event_id":row.id,"is_test":True,"event":event_out(row),"affected_users":affected,"note":"Evento de prueba; nunca equivale a evento oficial."}

@router.get('/events')
def list_events(limit:int=Query(20,ge=1,le=100),include_test:bool=False,user:User=Depends(current_user),db:Session=Depends(get_db)):
    q=select(EmergencyEvent)
    # Los eventos sintéticos son visibles solo a roles de laboratorio/administración.
    if user.role != 'ADMIN':
        include_test=False
    if not include_test:q=q.where(EmergencyEvent.is_test==False)  # noqa:E712
    rows=db.scalars(q.order_by(EmergencyEvent.starts_at.desc()).limit(limit)).all()
    viewer = _viewer_location(db, user.id)
    return [event_out(r, viewer) for r in rows]

@router.get('/events/{event_id}')
def get_event(event_id:str,user:User=Depends(current_user),db:Session=Depends(get_db)):
    row=db.get(EmergencyEvent,event_id)
    if not row or (row.is_test and user.role != 'ADMIN'): raise HTTPException(404,'Evento no encontrado')
    return event_out(row, _viewer_location(db, user.id))

@router.post('/events/{event_id}/reprocess')
def reprocess(event_id:str,user:User=Depends(require_roles('ADMIN')),db:Session=Depends(get_db)):
    row=db.get(EmergencyEvent,event_id)
    if not row: raise HTTPException(404,'Evento no encontrado')
    affected=trigger_checkins(db,row);audit(db,user.id,'EVENT_REPROCESS','event',row.id,metadata={"affected":affected});db.commit();return {"event_id":row.id,"affected_users":affected}

@router.get('/official/sgc/recent')
def sgc_recent_catalog(limit:int=Query(50,ge=1,le=200),user:User=Depends(current_user),
                       db:Session=Depends(get_db)):
    """Catalogo observado, no equivale a avisos de emergencia ni a prediccion."""
    q=(select(EmergencyEvent)
       .where(EmergencyEvent.source == 'SGC', EmergencyEvent.type == 'EARTHQUAKE',
              EmergencyEvent.is_test == False)  # noqa: E712
       .order_by(EmergencyEvent.starts_at.desc()).limit(limit))
    rows=db.scalars(q).all()
    viewer = _viewer_location(db, user.id)
    result = [event_out(row, viewer) for row in rows]
    return {"source":"SGC", "kind":"catalogue", "alerting_guaranteed":False,
            "events":result}


@router.post('/events/sync/sgc')
async def sync_sgc(user:User=Depends(require_roles('ADMIN'))):
    from app.services.sgc_sync import sync_sgc_once
    try:
        return await sync_sgc_once(user.id)
    except Exception as exc:
        raise HTTPException(502, 'No fue posible actualizar los sismos. Los datos anteriores siguen disponibles.') from exc


@router.get('/official/sgc/status')
def sgc_status(user: User = Depends(current_user), db: Session = Depends(get_db)):
    from app.services.sgc_sync import source_status
    return source_status(db, admin=user.role == "ADMIN")


@router.get('/official/usgs/status')
def usgs_status(user: User = Depends(current_user)):
    return {'source':'USGS','enabled':settings.usgs_poll_enabled,'mode':'manual_comparison','triggers_checks':False}


@router.post('/events/sync/usgs')
async def compare_usgs(user: User = Depends(require_roles('ADMIN')),db: Session = Depends(get_db)):
    """Read-only comparison. Only SGC ingestion may initiate real check-ins."""
    if not settings.usgs_poll_enabled:
        raise HTTPException(409, 'Contraste USGS desactivado')
    from app.adapters.usgs import UsgsEarthquakeAdapter
    try:
        items = await UsgsEarthquakeAdapter().fetch_recent()
    except Exception as exc:
        raise HTTPException(502, 'No fue posible consultar el catálogo USGS') from exc
    audit(db,user.id,'USGS_COMPARE','source',metadata={'fetched':len(items)})
    db.commit()
    return {'fetched':len(items),'created':0,'events':[{k:v for k,v in i.items() if k!='raw'} for i in items]}
