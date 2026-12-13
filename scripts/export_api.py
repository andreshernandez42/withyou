"""Exporta OpenAPI y crea una colección Postman con escenario autónomo y catálogo."""
import json,re,sys
from pathlib import Path
from collections import defaultdict
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'backend'))
from app.main import app
spec=app.openapi()
def dump(p,o):p.write_text(json.dumps(o,ensure_ascii=False,indent=2),encoding='utf8')
dump(root/'openapi.json',spec)
def request(label,method,path,payload=None,verify=None,auth=True):
    url='{{baseUrl}}'+path
    body={'method':method,'header':[],'url':{'raw':url,'host':['{{baseUrl}}'],'path':path.strip('/').split('/')}}
    if auth:body['header'].append({'key':'Authorization','value':'Bearer {{accessToken}}'})
    if payload is not None:
        body['header'].append({'key':'Content-Type','value':'application/json'})
        body['body']={'mode':'raw','raw':json.dumps(payload,indent=2,ensure_ascii=False)}
    item={'name':label,'request':body}
    if verify:
        code,extra=verify
        item['event']=[{'listen':'test','script':{'type':'text/javascript','exec':[
            'pm.test("Estado HTTP",()=>pm.response.to.have.status('+str(code)+'));',
            'const wyResponse=pm.response.json();',extra]}}]
    return item
def demo(label,m,p,payload,code=200,extra='',auth=True):
    return request(label,m,'/api/v1'+p,payload,(code,extra),auth)
smoke=[demo('Disponibilidad','GET','/health/ready',None,200,'pm.test("BD disponible",()=>pm.expect(wyResponse.database).to.eql("ok"));',False),
demo('Registro sintético','POST','/auth/register',{'full_name':'Laboratorio HTTP','email':'{{email}}','password':'{{password}}'},201,'pm.test("Usuario creado",()=>pm.expect(wyResponse.id).to.be.a("string"));',False),
demo('Inicio de sesión','POST','/auth/login',{'email':'{{email}}','password':'{{password}}'},200,'pm.variables.set("accessToken",wyResponse.access_token);pm.variables.set("refresh",wyResponse.refresh_token);',False),
demo('Perfil','GET','/me',None,200,'pm.test("Rol adulto",()=>pm.expect(wyResponse.role).to.eql("USER"));'),
demo('Ubicación de prueba','POST','/checkpoints',{'latitude':4.711,'longitude':-74.072},201,'pm.test("Cifrado abstraído",()=>pm.expect(wyResponse).not.to.have.property("encrypted_location"));'),
demo('Último punto','GET','/checkpoints/me/latest',None,200,'pm.test("Posición propia",()=>pm.expect(wyResponse.level).to.eql("EXACT"));'),
demo('Simulación reservada','POST','/test/emergency-events',{'type':'EARTHQUAKE','latitude':4.71,'longitude':-74.07,'magnitude':5.9},403),
demo('Bienestar','POST','/safety/respond',{'status':'SAFE'},200,'pm.test("A salvo",()=>pm.expect(wyResponse.status).to.eql("SAFE"));'),
demo('Aviso SOS','POST','/sos',{},201,'pm.variables.set("sosId",wyResponse.id);'),
demo('Resolver','POST','/sos/{{sosId}}/resolve',{},200,'pm.test("Resuelto",()=>pm.expect(wyResponse.status).to.eql("RESOLVED"));'),
demo('Salir','POST','/auth/logout',{'refresh_token':'{{refresh}}'})]
smoke[0]['event'].append({'listen':'prerequest','script':{'type':'text/javascript','exec':['pm.variables.set("email",pm.variables.replaceIn("lab-{{$guid}}@example.com"));pm.variables.set("password",pm.variables.replaceIn("{{$guid}}"));']}})
schemas=spec['components']['schemas']
def sample(s):
    if '$ref' in s:return sample(schemas[s['$ref'].split('/')[-1]])
    if 'anyOf' in s:return sample(s['anyOf'][0])
    if 'default' in s:return s['default']
    if 'properties' in s:return {k:('{{'+k+'}}' if k in ('email','password','refresh_token') or k.endswith('_id') else sample(v)) for k,v in s['properties'].items() if k in s.get('required',[]) or v.get('default') is not None}
    if 'pattern' in s:return s['pattern'].strip('^()$').split('|')[0]
    return {'integer':1,'boolean':False,'array':[],'number':0}.get(s.get('type'),'Ejemplo')
groups=defaultdict(list)
for path,methods in spec['paths'].items():
    for m,op in methods.items():
        js=op.get('requestBody',{}).get('content',{}).get('application/json',{}).get('schema')
        item=request(m.upper()+' '+path,m.upper(),re.sub(r'\{(\w+)\}',r'{{\1}}',path),sample(js) if js else None,auth='security' in op)
        q=[{'key':x['name'],'value':str(sample(x['schema'])).lower(),'disabled':not x.get('required',False)} for x in op.get('parameters',[]) if x['in']=='query']
        if q:item['request']['url']['query']=q
        groups[(op.get('tags')or['Sistema'])[0]].append(item)
catalog=[{'name':k,'item':v} for k,v in groups.items()]
out={'info':{'name':'WithYou 1.1 · Pruebas y referencia','description':'Ejecute solo la carpeta 01 Laboratorio. El catálogo contiene operaciones manuales, entre ellas acciones que cambian información. Reemplace las variables en un entorno privado.','schema':'https://schema.getpostman.com/json/collection/v2.1.0/collection.json'},'variable':[{'key':'baseUrl','value':'http://127.0.0.1:8000'}],'item':[{'name':'01 Laboratorio','item':smoke},{'name':'02 Catálogo manual','item':catalog}]}
dump(root/'postman/WithYou.postman_collection.json',out)
print(len(spec['paths']),'rutas,',sum(map(len,groups.values())),'operaciones')

