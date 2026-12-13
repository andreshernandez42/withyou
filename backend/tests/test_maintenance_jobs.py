def test_worker_tasks_in_process():
    from app.workers.tasks import maintenance_task,sgc_poll_task
    assert sgc_poll_task.run()=={'enabled':False}
    assert isinstance(maintenance_task.run(),dict)

def test_openapi_and_profile_require_bearer(client):
    schema=client.get('/openapi.json').json()
    assert schema['paths']['/api/v1/me']['get']['security']==[{'HTTPBearer':[]}]
    assert 'security' not in schema['paths']['/api/v1/auth/login']['post']
    assert client.get('/api/v1/me').status_code==401
