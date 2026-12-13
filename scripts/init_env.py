"""Create a private local environment without shipping credentials. Stdlib only."""
import argparse
import base64
import os
from pathlib import Path
import secrets


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--demo', action='store_true', help='Allow synthetic events in local lab')
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    dest = root / '.env'
    db = secrets.token_hex(24)
    values = {
        'POSTGRES_PASSWORD': db,
        'DATABASE_URL': f'postgresql+psycopg://withyou:{db}@db:5432/withyou',
        'TOKEN_SECRET': secrets.token_urlsafe(48),
        'FIELD_ENCRYPTION_KEY': base64.urlsafe_b64encode(secrets.token_bytes(32)).decode(),
        'ALLOW_TEST_ENDPOINTS': str(args.demo).lower(),
    }
    for name in ('ANDRES', 'MAMA', 'AMIGA', 'VECINO'):
        values[f'DEMO_{name}_PASSWORD'] = secrets.token_urlsafe(24)
    lines = []
    for line in (root / '.env.example').read_text().splitlines():
        key = line.split('=', 1)[0]
        lines.append(f'{key}={values.pop(key)}' if key in values else line)
    lines.extend(f'{k}={v}' for k, v in values.items())
    try:
        fd = os.open(dest, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        raise SystemExit('Ya existe .env. No se sobrescribe: rotación requiere procedimiento y respaldo.')
    with os.fdopen(fd, 'w') as out:
        out.write('\n'.join(lines) + '\n')
    print('Entorno privado generado. No publicar .env. Configure ACL locales en Windows.')


if __name__ == '__main__':
    main()
