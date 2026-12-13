"""Dos API Uvicorn locales y Nginx de laboratorio. Ninguna conexión de producción."""
import json,shutil,subprocess,sys,tempfile,time,os,uuid
from pathlib import Path
import httpx
root=Path(__file__).resolve().parents[1]
binary=shutil.which(os.getenv('NGINX_BIN','nginx'))
if not binary:raise SystemExit('Requiere Nginx instalado o NGINX_BIN')
with tempfile.TemporaryDirectory(prefix='wy-ha-') as tmp:
    work=Path(tmp)
    env=dict(os.environ,WITHYOU_DATA=tmp,APP_ENV='development',DATABASE_URL='sqlite:///'+(work/'withyou.db').as_posix(),SGC_POLL_ENABLED='false',CELERY_ENABLED='false',AUTO_CREATE_SCHEMA='false',TRUSTED_HOSTS='127.0.0.1,localhost')
    subprocess.run([sys.executable,str(root/'scripts/run_local.py'),'--prepare'],env=env,stdout=subprocess.DEVNULL,check=True)
    env.update(json.loads((work/'config.json').read_text()))
    conf=(root/'nginx/nginx.conf').read_text().replace('api1:8000','127.0.0.1:18001').replace('api2:8000','127.0.0.1:18002').replace('listen 80;','listen 127.0.0.1:18080;\n    add_header X-Upstream $upstream_addr always;')
    conf=conf.replace('http {','http {\n access_log off;\n'+'\n'.join(t+'_temp_path '+tmp+'/'+t+';' for t in ['client_body','proxy','fastcgi','uwsgi','scgi']))
    path=work/'nginx.conf'
    path.write_text('daemon off;\npid '+tmp+'/nginx.pid;\nerror_log stderr;\n'+conf)
    procs=[]
    with httpx.Client(trust_env=False,timeout=6) as c, open(work/'lab.log','w') as log:
        def start(cmd,cwd):
            p=subprocess.Popen(cmd,cwd=cwd,env=env,stdout=log,stderr=log)
            procs.append(p)
            return p
        def ready(port):
            for _ in range(100):
                try:
                    r=c.get(f'http://127.0.0.1:{port}/api/v1/health/ready')
                    if r.status_code==200:return r
                except httpx.HTTPError:pass
                time.sleep(.10)
            log.flush()
            raise RuntimeError((work/'lab.log').read_text()[-650:])
        try:
            for port in [18001,18002]:
                start([sys.executable,'-m','uvicorn','app.main:app','--host','127.0.0.1','--port',str(port)],root/'backend')
                ready(port)
            start([binary,'-p',tmp+'/','-c',str(path),'-e','stderr'],work)
            before=[ready(18080).headers['x-upstream'] for i in range(4)]
            assert set(before)=={'127.0.0.1:18001','127.0.0.1:18002'}
            t=time.perf_counter()
            procs[0].terminate();procs[0].wait(timeout=10)
            first=c.get('http://127.0.0.1:18080/api/v1/health/ready')
            elapsed=round((time.perf_counter()-t)*1000,2)
            afterward=[first]+[c.get('http://127.0.0.1:18080/api/v1/health/ready') for _ in range(4)]
            assert all(i.status_code==200 and i.headers['x-upstream'].endswith(':18002') and i.json()['database']=='ok' for i in afterward)
            assert any('18001,' in i.headers['x-upstream'] for i in afterward)
            print(json.dumps(dict(escenario='E25',nginx=subprocess.run([binary,'-v'],capture_output=True,text=True).stderr.strip(),antes=before,despues=[i.headers['x-upstream'] for i in afterward],http=[i.status_code for i in afterward],ms_hasta_primer_200=elapsed,objetivo_de_laboratorio_ms=5000,alcance='GET de disponibilidad en un host, SQLite compartida, sin contenedores ni replicación'),indent=2,ensure_ascii=False))
            assert elapsed<5000
        finally:
            for p in reversed(procs):
                if p.poll() is None:p.terminate();p.wait(timeout=10)
