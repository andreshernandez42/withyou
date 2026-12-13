from __future__ import annotations
from urllib.parse import urlparse
import httpx
from app.core.config import settings

class SirdecOpenDataAdapter:
    """Fuente pública histórica SODA, nunca integración operativa SIRDEC."""
    async def preview(self, limit: int = 20, offset: int = 0) -> dict:
        limit = max(1, min(limit, 200))
        offset = max(0, offset)
        parsed = urlparse(settings.sirdec_soda_url)
        if parsed.scheme != 'https' or parsed.netloc != 'www.datos.gov.co' or not parsed.path.startswith('/resource/'):
            raise ValueError('SIRDEC_SODA_URL debe apuntar a datos.gov.co/resource/')
        dataset_id = parsed.path.rsplit('/', 1)[-1].removesuffix('.json')
        metadata_url = f'https://www.datos.gov.co/api/views/{dataset_id}'
        metadata = {}
        params = {'$select': 'count(*) as total', '$limit': limit, '$offset': offset}
        async with httpx.AsyncClient(timeout=20, follow_redirects=True) as client:
            response = await client.get(settings.sirdec_soda_url, params=params)
            response.raise_for_status()
            if 'json' not in response.headers.get('content-type','').lower():
                raise ValueError('Datos Abiertos no devolvió JSON')
            rows = response.json()
            if not isinstance(rows,list):
                raise ValueError('Respuesta SODA inesperada: se espera una lista')
            try:
                mr=await client.get(metadata_url,params={'f':'json'})
                mr.raise_for_status()
                if 'json' in mr.headers.get('content-type','').lower():
                    value=mr.json()
                    if isinstance(value,dict):metadata=value
            except (httpx.RequestError,httpx.HTTPStatusError,ValueError):
                pass  # La muestra pública sigue siendo útil sin metadata.
        return {
            'source':'Instituto Nacional de Medicina Legal / Datos Abiertos Colombia',
            'dataset_url':settings.sirdec_soda_url,
            'metadata_url':metadata_url,
            'dataset_title':metadata.get('name'),
            'metadata_last_updated':metadata.get('rowsUpdatedAt'),
            'cutoff':settings.sirdec_dataset_cutoff,
            'records':[{'total':str(r['total'])} for r in rows if isinstance(r,dict) and str(r.get('total','')).isdigit()],
            'warning':'Datos históricos; la actualización de metadata NO demuestra fecha de corte del contenido. No equivalen a un caso operativo.',
        }

    def public_portal(self) -> dict:
        return {'url':settings.sirdec_public_portal_url, 'mode':'human_interaction',
                'captcha':True, 'note':'No se automatiza ni elude CAPTCHA.'}
