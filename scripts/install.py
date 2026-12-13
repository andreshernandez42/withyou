"""Crea el entorno aislado una vez. Reinstala al cambiar requirements.txt."""
import sys,os,subprocess,hashlib,venv
from pathlib import Path
root=Path(__file__).resolve().parents[1]
if not ((3,11)<=sys.version_info[:2]<(3,14)):
    raise SystemExit("Utilice Python 3.11 a 3.13 de 64 bits. Se probó Python 3.12.")
home=root/'.venv'
py=home/('Scripts/python.exe' if os.name=='nt' else 'bin/python')
req=root/'backend/requirements.txt'
key=hashlib.sha256(req.read_bytes()).hexdigest()
stamp=home/'installed.txt'
if not py.exists():venv.EnvBuilder(with_pip=True).create(home)
if not stamp.exists() or stamp.read_text()!=key:
    subprocess.check_call([str(py),'-m','pip','install','-r',str(req)])
    stamp.write_text(key)
raise SystemExit(subprocess.call([str(py),str(root/'scripts/run_local.py'),*sys.argv[1:]]))
