"""Regresiones funcionales reproducibles sobre API local y datos sintéticos."""
from datetime import timedelta
from sqlalchemy import select
from app.models import Checkpoint, ConsentPolicy, WelfareCheck, SafetyStatus, SOSSession
from app.services.timeutils import utcnow
from app.services.vault import cleanup_expired
from app.services.events import process_safety_timeouts
from conftest import auth, login, register
from test_core_flow import setup_circle


def checkpoint(client, s):
    return client.post('/api/v1/checkpoints', headers=auth(s['ta']), json={'latitude':4.711, 'longitude':-74.072})


def welfare(client, s):
    response = client.post('/api/v1/welfare-checks', headers=auth(s['tm']), json={'subject_user_id':s['a']['id']})
    assert response.status_code == 201, response.text
    return response.json()['id']


def confirm(client, s, wid):
    return client.post(f'/api/v1/welfare-checks/{wid}/quorum', headers=auth(s['tf']), json={'response':'ALSO_CONCERNED'})


def test_invitation_before_registration_is_delivered(client):
    register(client, 'Invitante', 'owner@example.com')
    token = login(client, 'owner@example.com')['access_token']
    invite = client.post('/api/v1/trusted-contacts', headers=auth(token), json={'contact_name':'Nuevo contacto','contact_email':'future@example.com'})
    assert invite.status_code == 201
    register(client, 'Contacto futuro', 'future@example.com')
    recipient = login(client, 'future@example.com')['access_token']
    incoming = client.get('/api/v1/trusted-contacts/invitations', headers=auth(recipient)).json()
    assert len(incoming) == 1
    assert incoming[0]['owner_name'] == 'Invitante'
    accepted = client.post(f"/api/v1/trusted-contacts/{invite.json()['id']}/accept", headers=auth(recipient), json={'accept':True})
    assert accepted.status_code == 200


def test_blank_names_rejected(client):
    response = client.post('/api/v1/auth/register', json={'full_name':'   ','email':'blank@example.com','password':'StrongPass2026!'})
    assert response.status_code == 422


def test_disabled_location_policy_grants_nothing(client, db):
    s = setup_circle(client, db)
    checkpoint(client, s)
    policy = db.scalar(select(ConsentPolicy).where(ConsentPolicy.user_id==s['a']['id']))
    policy.allow_exact_location = False
    policy.allow_coarse_location = False
    db.commit()
    response = client.post('/api/v1/sos', headers=auth(s['ta']), json={})
    assert response.status_code == 201
    assert response.json()['location_grants'] == 0
    wid = welfare(client, s)
    assert confirm(client, s, wid).status_code == 200
    assert client.get(f'/api/v1/welfare-checks/{wid}/location', headers=auth(s['tm'])).status_code == 403


def test_contact_permission_revocation_takes_effect_immediately(client, db):
    s = setup_circle(client, db)
    checkpoint(client, s)
    client.post('/api/v1/sos', headers=auth(s['ta']), json={})
    changed = client.patch(f"/api/v1/trusted-contacts/{s['contact_ids'][0]}", headers=auth(s['ta']), json={'can_view_checkpoint':False})
    assert changed.status_code == 200
    assert client.get(f"/api/v1/checkpoints/{s['a']['id']}/latest", headers=auth(s['tm'])).status_code == 403


def test_policy_disable_revokes_contextual_grants(client, db):
    s = setup_circle(client, db)
    checkpoint(client, s)
    client.post('/api/v1/sos', headers=auth(s['ta']), json={})
    pid = client.get('/api/v1/policies', headers=auth(s['ta'])).json()[0]['id']
    assert client.delete(f'/api/v1/policies/{pid}', headers=auth(s['ta'])).status_code == 200
    assert client.get(f"/api/v1/checkpoints/{s['a']['id']}/latest", headers=auth(s['tm'])).status_code == 403


def test_closed_welfare_cannot_reopen_and_pending_is_cleared(client, db):
    s = setup_circle(client, db)
    wid = welfare(client, s)
    response = client.post(f'/api/v1/welfare-checks/{wid}/close', headers=auth(s['tm']), json={'outcome':'CLOSED_OTHER'})
    assert response.status_code == 200
    assert confirm(client, s, wid).status_code == 409
    pending = client.get('/api/v1/safety/pending', headers=auth(s['ta'])).json()
    assert all(x['welfare_check_id'] != wid for x in pending)


def test_quorum_requires_current_permission_and_is_visible_to_circle(client, db):
    s = setup_circle(client, db)
    wid = welfare(client, s)
    visible = client.get('/api/v1/welfare-checks', headers=auth(s['tf'])).json()
    assert wid in {x['id'] for x in visible}
    client.patch(f"/api/v1/trusted-contacts/{s['contact_ids'][1]}", headers=auth(s['ta']), json={'can_request_welfare':False})
    assert confirm(client, s, wid).status_code == 403


def test_withdrawn_quorum_revokes_only_welfare_grants(client, db):
    s = setup_circle(client, db)
    checkpoint(client, s)
    wid = welfare(client, s)
    assert confirm(client, s, wid).status_code == 200
    response = client.post(f'/api/v1/welfare-checks/{wid}/quorum', headers=auth(s['tf']), json={'response':'NOT_CONCERNED'})
    assert response.status_code == 200
    assert response.json()['quorum_count'] == 1
    assert client.get(f'/api/v1/welfare-checks/{wid}/location', headers=auth(s['tm'])).status_code == 403


def test_late_welfare_response_closes_no_response(client, db):
    s = setup_circle(client, db)
    wid = welfare(client, s)
    pending = db.scalar(select(SafetyStatus).where(SafetyStatus.welfare_check_id==wid))
    pending.expires_at = utcnow()-timedelta(seconds=1)
    db.commit()
    process_safety_timeouts(db)
    db.commit()
    response = client.post('/api/v1/safety/respond', headers=auth(s['ta']), json={'status':'SAFE','welfare_check_id':wid})
    assert response.status_code == 200, response.text
    assert client.get(f'/api/v1/welfare-checks/{wid}', headers=auth(s['tm'])).json()['status'] == 'LOCATED_SAFE'


def test_safety_response_has_one_context(client, db):
    s = setup_circle(client, db)
    response = client.post('/api/v1/safety/respond', headers=auth(s['ta']), json={'status':'SAFE','event_id':'event','welfare_check_id':'welfare'})
    assert response.status_code == 422


def test_personal_safety_recovered_and_duplicate_blocked(client, db):
    s = setup_circle(client, db)
    first = client.post('/api/v1/personal-safety/start', headers=auth(s['ta']), json={'silent':True})
    assert first.status_code == 201
    assert client.post('/api/v1/personal-safety/start', headers=auth(s['ta']), json={}).status_code == 409
    recovered = client.get('/api/v1/personal-safety/active', headers=auth(s['ta'])).json()
    assert recovered['id'] == first.json()['id']
    assert client.post(f"/api/v1/personal-safety/{recovered['id']}/stop", headers=auth(s['ta'])).status_code == 200
    assert client.get('/api/v1/personal-safety/active', headers=auth(s['ta'])).json()['active'] is False


def test_sos_recovered_and_resolved_grants_revoked(client, db):
    s = setup_circle(client, db)
    checkpoint(client, s)
    first = client.post('/api/v1/sos', headers=auth(s['ta']), json={'message':'Ayuda de prueba'})
    assert first.status_code == 201
    assert client.post('/api/v1/sos', headers=auth(s['ta']), json={}).status_code == 409
    recovered = client.get('/api/v1/sos/active', headers=auth(s['ta']))
    assert recovered.status_code == 200
    assert recovered.json()['id'] == first.json()['id']
    assert client.post(f"/api/v1/sos/{first.json()['id']}/resolve", headers=auth(s['ta'])).status_code == 200
    assert client.get('/api/v1/sos/active', headers=auth(s['ta'])).json()['active'] is False
    assert client.get(f"/api/v1/checkpoints/{s['a']['id']}/latest", headers=auth(s['tm'])).status_code == 403


def test_sos_session_must_belong_to_user(client, db):
    s = setup_circle(client, db)
    session = client.post('/api/v1/personal-safety/start', headers=auth(s['tm']), json={}).json()['id']
    response = client.post('/api/v1/sos', headers=auth(s['ta']), json={'personal_safety_session_id':session})
    assert response.status_code == 404


def test_expired_hold_does_not_extend_location_visibility(client, db):
    s = setup_circle(client, db)
    checkpoint(client, s)
    cp = db.scalar(select(Checkpoint).where(Checkpoint.user_id==s['a']['id']))
    cp.expires_at = utcnow()-timedelta(hours=2)
    cp.incident_hold = True
    cp.hold_expires_at = utcnow()-timedelta(hours=1)
    db.commit()
    assert client.get('/api/v1/checkpoints/me/latest', headers=auth(s['ta'])).status_code == 404
    assert client.get('/api/v1/checkpoints/me/history', headers=auth(s['ta'])).json() == []


def test_cleanup_detaches_historical_references(client, db):
    s = setup_circle(client, db)
    checkpoint(client, s)
    wid = welfare(client, s)
    sos = client.post('/api/v1/sos', headers=auth(s['ta']), json={}).json()['id']
    cp = db.scalar(select(Checkpoint).where(Checkpoint.user_id==s['a']['id']))
    cp.expires_at = utcnow()-timedelta(hours=2)
    cp.hold_expires_at = utcnow()-timedelta(hours=1)
    db.commit()
    assert cleanup_expired(db) == 1
    db.expire_all()
    assert db.get(WelfareCheck, wid).last_checkpoint_id is None
    assert db.get(SOSSession, sos).checkpoint_id is None


def test_history_timestamps_are_timezone_aware(client, db):
    s = setup_circle(client, db)
    checkpoint(client, s)
    record = client.get('/api/v1/checkpoints/me/latest', headers=auth(s['ta'])).json()
    assert record['created_at'].endswith(('+00:00','Z'))
    client.post('/api/v1/safety/respond', headers=auth(s['ta']), json={'status':'SAFE'})
    response = client.get('/api/v1/safety/history', headers=auth(s['ta']))
    assert response.status_code == 200
    assert response.json()[0]['status'] == 'SAFE'
    assert response.json()[0]['responded_at'].endswith(('+00:00','Z'))

def test_replay_checkpoint_on_reconnection(client,db):
    s=setup_circle(client,db)
    data={"latitude":4.7,"longitude":-74.0,"created_at":(utcnow()-timedelta(minutes=3)).isoformat()}
    def post():return client.post("/api/v1/checkpoints",headers=auth(s["ta"]),json=data)
    first=post();second=post()
    assert first.status_code==second.status_code==201 and first.json()["id"]==second.json()["id"]
    data['latitude']=4.9
    assert post().status_code==409
    assert db.query(Checkpoint).count()==1

def test_contextual_grant_survives_different_source(client,db):
    s=setup_circle(client,db)
    checkpoint(client,s)
    wid=welfare(client,s)
    confirm(client,s,wid)
    client.post('/api/v1/sos',headers=auth(s["ta"]),json={})
    assert client.get('/api/v1/welfare-checks/'+wid+'/location',headers=auth(s["tm"])).status_code==200

def test_closed_case_cannot_receive_new_reference(client,db):
    s=setup_circle(client,db)
    checkpoint(client,s)
    wid=welfare(client,s)
    confirm(client,s,wid)
    data={"subject_user_id":s["a"]["id"],"welfare_check_id":wid}
    r=client.post('/api/v1/cases',headers=auth(s["tm"]),json=data)
    assert r.status_code==201
    assert client.post('/api/v1/cases',headers=auth(s["tm"]),json=data).status_code==409
    path='/api/v1/cases/'+r.json()['id']
    assert client.patch(path,headers=auth(s["tm"]),json={"status":"CLOSED"}).status_code==200
    assert client.post(path+'/institutional-reference',headers=auth(s["tm"]),json={"source":"Demo","reference_number":"E-01"}).status_code==409
