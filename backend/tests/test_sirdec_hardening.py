import asyncio
import httpx
from app.adapters.sirdec import SirdecOpenDataAdapter


def test_sirdec_preview_shows_metadata_but_no_operational_claim(monkeypatch):
    original=httpx.AsyncClient
    def respond(req):
        if '/api/views/' in req.url.path:
            return httpx.Response(200,json={'name':'Histórico agosto 2026','rowsUpdatedAt':1790000000})
        assert req.url.params['$limit']=='10'
        assert req.url.params['$select']=='count(*) as total'
        return httpx.Response(200,json=[{'total':'13','identificador':'omitir'}])
    monkeypatch.setattr('app.adapters.sirdec.httpx.AsyncClient',
        lambda *args,**kwargs:original(transport=httpx.MockTransport(respond),**kwargs))
    result=asyncio.run(SirdecOpenDataAdapter().preview(limit=10))
    assert result['dataset_title']=='Histórico agosto 2026'
    assert result['cutoff']=='NO_VERIFICADO'
    assert result['records']==[{'total':'13'}]


def test_sirdec_rejects_html_even_if_http_200(monkeypatch):
    original=httpx.AsyncClient
    monkeypatch.setattr('app.adapters.sirdec.httpx.AsyncClient',
        lambda *args,**kwargs:original(transport=httpx.MockTransport(
            lambda req:httpx.Response(200,text='<html>No data</html>',headers={'content-type':'text/html'})),**kwargs))
    try:
        asyncio.run(SirdecOpenDataAdapter().preview())
        assert False, 'No se acepta HTML'
    except ValueError as ex:
        assert 'JSON' in str(ex)
