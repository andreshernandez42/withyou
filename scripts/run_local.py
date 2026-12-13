"""Arranque local autocontenido para un equipo. Usa solo datos ficticios."""
import argparse, base64, json, os, secrets, sys, threading, webbrowser, time
from functools import partial
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from urllib.request import build_opener,ProxyHandler
ROOT=Path(__file__).resolve().parents[1]
DATA=Path(os.getenv('WITHYOU_DATA',str(ROOT/'.local'))).resolve()
sys.path.insert(0,str(ROOT/'backend'))

def configure():
    DATA.mkdir(mode=0o700,parents=True,exist_ok=True)
    cfg=DATA/'config.json'
    if not cfg.exists():
        if (DATA/'withyou.db').exists():
            raise SystemExit('Falta config.json. Restaure primero la configuración del respaldo.')
        values={'TOKEN_SECRET':secrets.token_urlsafe(48),'FIELD_ENCRYPTION_KEY':base64.urlsafe_b64encode(os.urandom(32)).decode()}
        for key in ('ANDRES','MAMA','AMIGA','VECINO'):
            values[f'DEMO_{key}_PASSWORD']=secrets.token_urlsafe(18)
        with cfg.open('x',encoding='utf8') as f:json.dump(values,f)
        cfg.chmod(0o600)
    values=json.loads(cfg.read_text(encoding='utf8'))
    os.environ.update(values)
    os.environ.update(APP_ENV='development',DATABASE_URL='sqlite:///'+(DATA/'withyou.db').as_posix(),
        ALLOW_TEST_ENDPOINTS='true',AUTO_CREATE_SCHEMA='true',CELERY_ENABLED='false',FCM_ENABLED='false',
        SGC_POLL_ENABLED='false',SGC_SOURCE='arcgis',TRUSTED_HOSTS='127.0.0.1,localhost,10.0.2.2',
        ALLOWED_ORIGINS='http://127.0.0.1:8080,http://localhost:8080')
    from app import seed
    if not (DATA/'withyou.db').exists() or not (DATA/'initialized').exists():
        seed.run()
        (DATA/'initialized').touch()
    demo=DATA/'ACCESO_DEMO.txt'
    demo.write_text('Solo para demostración local. No compartir.\n'+'\n'.join(f'{mail}  {values[key]}' for _,mail,key,_,_ in seed.DEMO),encoding='utf8')
    demo.chmod(0o600)
    print('Cuentas de laboratorio disponibles en',demo,flush=True)
def open_when_ready():
    opener=build_opener(ProxyHandler({}))
    for _ in range(50):
        try:
            with opener.open('http://127.0.0.1:8000/api/v1/health/ready',timeout=1) as r:
                if r.status==200:break
        except OSError:time.sleep(.2)
    else:return
    webbrowser.open('http://127.0.0.1:8080/')
def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--api-only',action='store_true')
    cli.add_argument('--open',action='store_true')
    cli.add_argument('--prepare',action='store_true')
    args=cli.parse_args()
    configure()
    if args.prepare:return
    import uvicorn
    from app.main import app
    server=None
    if not args.api_only:
        web=ROOT/'web'
        if not (web/'main.dart.js').is_file():web=ROOT/'mobile/build/web'
        if not (web/'main.dart.js').is_file():
            raise SystemExit('Compile Flutter Web o utilice --api-only.')
        server=ThreadingHTTPServer(('127.0.0.1',8080),partial(SimpleHTTPRequestHandler,directory=str(web)))
        threading.Thread(target=server.serve_forever,daemon=True).start()
        print('With You   http://127.0.0.1:8080/   API   http://127.0.0.1:8000/docs',flush=True)
        if args.open:threading.Thread(target=open_when_ready,daemon=True).start()
    try:uvicorn.run(app,host='127.0.0.1',port=8000,access_log=False)
    finally:
        if server:server.shutdown()
if __name__=='__main__':main()
