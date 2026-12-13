"""Sondas de lectura sin personas, credenciales ni escritura en la base."""
from pathlib import Path
import asyncio,sys,json,datetime,httpx
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
from app.adapters.sgc_recent import SgcRecentAdapter
from app.adapters.sgc import SgcEarthquakeAdapter
from app.adapters.usgs import UsgsEarthquakeAdapter
from app.adapters.sirdec import SirdecOpenDataAdapter
from app.core.config import settings

async def check(label,func):
    try:
        r=await asyncio.wait_for(func(),timeout=35)
        if isinstance(r,list):return {'fuente':label,'resultado':'JSON procesado','eventos':len(r),'fecha_maxima':str(max([e['starts_at'] for e in r],default=None))}
        return {'fuente':label,**r}
    except Exception as e:
        return {'fuente':label,'error':type(e).__name__,'http':e.response.status_code if hasattr(e,'response') else None}
async def public(url,mode):
    async with httpx.AsyncClient(timeout=12) as client:
        r=await client.get(url)
        r.raise_for_status()
        x={'http':r.status_code,'tipo':r.headers.get('content-type',''),'url':url}
        if mode=='catalogo':
            data=r.json()
            x.update(titulo=data.get('name'),filas_actualizadas=data.get('rowsUpdatedAt'))
        if mode=='emsc':
            data=r.json()
            x.update(tipo_json=data.get('type'),eventos=len(data.get('features',[])))
        if mode=='portal':x.update(formulario='<form' in r.text.lower())
        return x
async def main():
    rr=await asyncio.gather(check('SGC ArcGIS',SgcEarthquakeAdapter().fetch_recent),check('SGC quincenal',SgcRecentAdapter().fetch_recent),check('USGS',UsgsEarthquakeAdapter().fetch_recent),
        check('SODA',SirdecOpenDataAdapter().preview),
        check('Datos abiertos',lambda:public('https://www.datos.gov.co/api/views/8hqm-7fdt','catalogo')),
        check('Portal público',lambda:public(settings.sirdec_public_portal_url,'portal')),
        check('EMSC',lambda:public('https://www.seismicportal.eu/fdsnws/event/1/query?format=json&limit=1','emsc')))
    print(json.dumps({'fecha_UTC':datetime.datetime.now(datetime.timezone.utc).isoformat(),'lecturas':rr},indent=2,ensure_ascii=False))
if __name__=='__main__':asyncio.run(main())
