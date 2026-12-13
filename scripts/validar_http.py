"""Laboratorio de aceptación HTTP aislado. Ejecutar con el Python del backend."""
import json, os, sqlite3, statistics, subprocess, sys, tempfile, time
from datetime import datetime, timezone
from pathlib import Path
import httpx
ROOT=Path(__file__).resolve().parents[1]
def now():return datetime.now(timezone.utc)
def stamp(x):return datetime.fromisoformat(x.replace('Z','+00:00'))
def delta(t1,t0):return round(1000*(stamp(t1)-stamp(t0)).total_seconds(),3)
def validate(home):
    result={'utc':now().isoformat(),'entorno':'Loopback API 8000, SQLite temporal, cliente HTTP automático. GPS y cuentas sintéticas.','muestras':[],'casos':{}}
    checks=result['casos']
    with httpx.Client(base_url="http://127.0.0.1:8000/api/v1",trust_env=False,timeout=10) as c:
        for _ in range(150):
            try:
                if c.get('/health/ready').status_code==200:break
            except httpx.HTTPError:pass
            time.sleep(.1)
        else:raise RuntimeError("No se inició la API local")
        config=json.loads((home/'config.json').read_text())
        def login(name):
            r=c.post('/auth/login',json={'email':name.lower()+'@example.com','password':config['DEMO_'+name+'_PASSWORD']})
            assert r.status_code==200
            return {'Authorization':'Bearer '+r.json()['access_token']}
        A,M,F,V=map(login,['ANDRES','MAMA','AMIGA','VECINO'])
        def req(headers,path,data=None,expected=(200,201),method=None):
            r=c.request(method or ('GET' if data is None else 'POST'),path,json=data,headers=headers)
            assert r.status_code in expected,(path,r.status_code)
            return r.json()
        uid=req(A,'/me')['id']
        pos={'latitude':4.711,'longitude':-74.072,'accuracy_m':10}
        def event(kind='EARTHQUAKE',mag=6.5,lat=4.71):
            return req(A,'/test/emergency-events',dict(type=kind,latitude=lat,longitude=-74.07,magnitude=mag,radius_km=40))
        for n in range(10):
            origin=now().isoformat()
            delay=[0,.25,1][n%3]
            if delay:time.sleep(delay)
            cp=req(A,'/checkpoints',dict(pos,created_at=origin))
            e=event()
            assert e['affected_users']==[uid] and e['is_test']
            id=e['event_id']
            found=[a for a in req(A,'/notifications?pending_only=true') if a['metadata'].get('event_id')==id and a['type']=='SAFETY_CHECK']
            assert len(found)==1 and found[0]['metadata']['is_test']
            assert req(A,'/notifications/'+found[0]['id']+'/read',{})['status']=='READ'
            ans=req(A,'/safety/respond',{'event_id':id,'status':'SAFE'})
            stored=next(x for x in req(A,'/safety/history') if x['id']==ans['id'])
            result['muestras'].append(dict(n=n+1,espera_inducida_ms=1000*delay,creado=cp['created_at'],sincronizado=cp['synced_at'],sync_ms=delta(cp['synced_at'],cp['created_at']),evento=e['event']['starts_at'],respuesta=stored['responded_at'],ttc_ms=delta(stored['responded_at'],e['event']['starts_at']),in_app_leido=True))
        checks['E01']='10 sismos relevantes, 10 verificaciones asignadas'
        checks['E23']='10 marcadores TEST en evento y aviso. Cuenta no administradora sin simulacros.'
        assert not req(M,'/events?include_test=true')
        assert not event(mag=3.0)['affected_users'] and not event(lat=10.0)['affected_users']
        checks['E02']='M3 y sismo lejano excluidos'
        for k,t in [('E03','LANDSLIDE'),('E04','FLOOD')]:
            e=event(t,None)
            assert e['affected_users']==[uid]
            req(A,'/safety/respond',{'event_id':e['event_id'],'status':'SAFE'})
            checks[k]=t+' TEST con asignación, consulta y respuesta'
        for k,s in [('E05','SAFE'),('E07','HELP_REQUIRED'),('E08','UNABLE_TO_EXIT')]:
            req(A,'/safety/respond',{'status':s})
            for user in [M,F]:
                r=req(user,'/notifications')
                assert any(n['metadata'].get('status')==s for n in r)
            if k!='E05':assert req(M,'/checkpoints/'+uid+'/latest')['level']=='EXACT'
            checks[k]=s+' visible a dos contactos habilitados'
        third=req(A,'/trusted-contacts',{'contact_name':'Vecino','contact_email':'vecino@example.com','can_view_checkpoint':True})
        req(V,'/trusted-contacts/'+third['id']+'/accept',{'accept':True})
        pol=req(A,'/policies')[0]
        req(A,'/policies/'+pol['id'],dict(pol,allow_exact_location=False,allow_coarse_location=True,quorum_required=2),method='PUT')
        route='/checkpoints/'+uid+'/latest'
        req(M,route,expected=(403,))
        assert any(i['result']=='DENIED' for i in req(A,'/privacy/access-history'))
        checks['E14']='Denegación 403 y evento DENIED visible al titular'
        w=req(M,'/welfare-checks',{'subject_user_id':uid})
        base='/welfare-checks/'+w['id']
        req(M,base+'/location',expected=(403,))
        checks['E09']='Primera solicitud denegada con 403'
        w=req(F,base+'/quorum',{'response':'ALSO_CONCERNED'})
        assert w['quorum_count']==2
        loc=req(M,base+'/location')
        assert loc['level']=='COARSE' and loc['location']=={'lat':4.71,'lon':-74.07}
        req(V,base+'/location',expected=(403,))
        checks['E10']='Dos de tres. Solo quienes votaron ven punto aproximado'
        time.sleep(1.2)
        assert req(M,route)['age_seconds']>0
        checks['E11']='Sin nuevos envíos. Última posición con antigüedad positiva. Apagado emulado por cese de envío.'
        contact=next(x for x in req(A,'/trusted-contacts') if x['contact_email']=='mama@example.com')
        req(A,'/trusted-contacts/'+contact['id'],method='DELETE')
        req(M,route,expected=(403,))
        checks['E15']='Revocación inmediata comprobada'
        req(A,base+'/close',{'outcome':'CLOSED_OTHER'})
        mode=req(A,'/personal-safety/start',{'notify_contact_ids':[third['id']]})
        assert any(n['metadata'].get('session_id')==mode['id'] for n in req(V,'/notifications'))
        assert not any(n['metadata'].get('session_id')==mode['id'] for n in req(F,'/notifications'))
        req(A,'/personal-safety/'+mode['id']+'/stop',{})
        checks['E18']='Ventana de refuerzo creada. Recibe solo el contacto elegido. Cierre 200.'
        sos=req(A,'/sos',{})
        assert req(A,'/sos/active')['active']
        req(A,'/sos/'+sos['id']+'/resolve',{})
        assert not req(A,'/sos/active')['active']
        result['sos']='Creación, recuperación y resolución confirmadas'
        start=time.perf_counter()
        with sqlite3.connect(home/'withyou.db') as db,sqlite3.connect(home/'copy.db') as backup,sqlite3.connect(home/'restore.db') as restored:
            db.backup(backup);backup.backup(restored)
            assert restored.execute('PRAGMA integrity_check').fetchone()==('ok',)
            assert not restored.execute('PRAGMA foreign_key_check').fetchall()
            names=[a[0] for a in db.execute("select name from sqlite_master where type='table' and name not like 'sqlite_%'")]
            for t in names:
                query='SELECT * FROM "'+t+'" ORDER BY rowid'
                assert db.execute(query).fetchall()==restored.execute(query).fetchall()
        checks['E24']={'tablas_identicas':len(names),'integridad':'ok','total_ms':round(1000*(time.perf_counter()-start),2)}
    samples=result['muestras']
    def summary(k):
        data=[s[k] for s in samples]
        return dict(media=round(statistics.mean(data),3),mediana=round(statistics.median(data),3),min=min(data),max=max(data))
    result['resumen']={'n':len(samples),'ttc_ms':summary('ttc_ms'),'sync_ms':summary('sync_ms'),'leidos':sum(x['in_app_leido'] for x in samples),'canal':'IN_APP'}
    return result
if __name__=='__main__':
    with tempfile.TemporaryDirectory(prefix='withyou-http-') as tmp:
        with httpx.Client(trust_env=False,timeout=1) as client:
            try:client.get('http://127.0.0.1:8000/')
            except httpx.ConnectError:pass
            else:raise SystemExit('Cierre primero la demostración local en 8000.')
        proc=subprocess.Popen([sys.executable,str(ROOT/'scripts/run_local.py'),'--api-only'],env=dict(os.environ,WITHYOU_DATA=tmp),stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try:print(json.dumps(validate(Path(tmp)),indent=2,ensure_ascii=False))
        finally:proc.terminate();proc.wait(timeout=15)
