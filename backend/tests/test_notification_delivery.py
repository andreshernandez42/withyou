from dataclasses import replace
from app.models import User, Notification, Device
from app.core.security import hash_password
from app.services import notifications
from sqlalchemy import select
import pytest


def make_notification(db):
    user = User(full_name='Prueba sintética', email='push-test@example.invalid', password_hash=hash_password('test-only-password'), role='USER')
    db.add(user); db.flush()
    n = Notification(user_id=user.id, type='TEST', title='Prueba', body='Mensaje sintético', channel='IN_APP')
    db.add(n); db.commit()
    return n


def test_fcm_disabled_retains_pending(db, monkeypatch):
    n = make_notification(db)
    monkeypatch.setattr(notifications, 'settings', replace(notifications.settings, fcm_enabled=False))
    result = notifications.dispatch_pending_notifications(db)
    assert result == {'sent': 0, 'failed': 0, 'deferred_in_app': 1}
    assert n.status == 'PENDING'
    assert n.delivery_attempts == 0


def test_fcm_unconfigured_retains_pending(db, monkeypatch):
    n = make_notification(db)
    monkeypatch.setattr(notifications, 'settings', replace(notifications.settings, fcm_enabled=True, firebase_credentials_path=''))
    assert notifications.dispatch_pending_notifications(db)['deferred_in_app'] == 1
    assert n.status == 'PENDING'


def test_no_pending_is_noop(db):
    assert notifications.dispatch_pending_notifications(db) == {'sent': 0, 'failed': 0, 'deferred_in_app': 0}

@pytest.mark.parametrize("accepted",[True,False])
def test_provider_contract_and_retry_cap(db,monkeypatch,accepted):
    from firebase_admin import messaging
    n=make_notification(db)
    db.add(Device(user_id=n.user_id,device_uid="DEVICE-TEST",push_token="stub"));db.commit()
    monkeypatch.setattr(notifications,'settings',replace(notifications.settings,fcm_enabled=True))
    monkeypatch.setattr(notifications,'_firebase_app',lambda:object())
    calls=[]
    def fake(msg):
        calls.append(msg)
        if not accepted:raise RuntimeError('error controlado')
        return 'simulated'
    monkeypatch.setattr(messaging,'send',fake)
    for _ in range(4):notifications.dispatch_pending_notifications(db)
    assert len(calls)==(1 if accepted else 3)
    assert n.status==('SENT' if accepted else 'FAILED')
    assert n.read_at is None
    assert calls[0].data=={"notification_id":n.id} and n.body not in calls[0].notification.body
    if not accepted:assert n.last_error=='RuntimeError'
