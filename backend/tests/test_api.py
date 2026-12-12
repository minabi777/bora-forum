import io
import logging
from sqlalchemy import select
from app.models import User, Message
from app.main import logger
from app.security import verify_password
from conftest import login

PASSWORD = 'Strong!Pass123'


def register(client, name='newarmy', password=PASSWORD, **extra):
    return client.post('/api/register', json={'login': name, 'password': password, **extra})


def create_topic(client):
    login(client)
    response = client.post('/api/topics', json={
        'title': 'Новая тема', 'category': 'music', 'body': 'Первое сообщение',
    })
    assert response.status_code == 201
    return response.json()['id']


def reply(client, topic):
    response = client.post(f'/api/topics/{topic}/messages', json={'body': 'Мой ответ'})
    assert response.status_code == 201
    return response.json()['id']


def test_registration(setup):
    client, app = setup
    assert register(client).status_code == 201
    assert register(client, 'another').status_code == 201
    with app.state.session_factory() as db:
        users = list(db.scalars(select(User).where(User.login.in_(['newarmy', 'another']))))
        assert len(users) == 2
        for user in users:
            assert user.password_hash.startswith('$argon2id$')
            assert PASSWORD not in user.password_hash
            assert verify_password(app.state.settings, PASSWORD, user.password_hash)
            assert user.role.name == 'user'
        assert users[0].password_hash != users[1].password_hash


def test_duplicate(client):
    assert register(client).status_code == 201
    assert register(client).status_code == 409


def test_validation(client):
    for password in ['short', 'abcdefgh!1', 'ABCDEFGH!1', 'Abcdefgh!', 'Abcdefgh1']:
        response = register(client, password=password)
        assert response.status_code == 422
        assert password not in response.text
    assert register(client, 'кириллица').status_code == 422
    assert register(client, role='admin').status_code == 422


def test_session_and_csrf(client):
    assert client.get('/api/me').status_code == 401
    assert client.post('/api/login', json={'login': 'admin', 'password': 'wrong'}).status_code == 401
    assert client.post('/api/login', headers={'Origin': 'https://other.example'}, json={
        'login': 'admin', 'password': 'TestOnly!123',
    }).status_code == 403
    response = client.post('/api/login', json={'login': 'user', 'password': 'TestOnly!123'})
    assert response.status_code == 200
    cookie = response.headers['set-cookie'].lower()
    assert 'httponly' in cookie and 'samesite=strict' in cookie
    assert 'access_token' not in response.json()
    assert client.get('/api/me').json()['role'] == 'user'
    assert client.post('/api/logout', headers={'Origin': 'https://other.example'}).status_code == 403
    assert client.get('/api/me').status_code == 200
    client.headers.pop('Origin')
    assert client.post('/api/logout').status_code == 403
    client.headers['Origin'] = 'http://testserver'
    assert client.post('/api/logout').status_code == 200
    assert client.get('/api/me').status_code == 401
    client.cookies.set('bora_session', 'fake')
    assert client.get('/api/me').status_code == 401


def test_user_allowed_own_message(client):
    topic = create_topic(client)
    message = reply(client, topic)
    assert client.put(f'/api/messages/{message}', json={'body': 'Изменено'}).status_code == 200
    assert client.get(f'/api/topics/{topic}').json()['messages'][1]['body'] == 'Изменено'
    assert client.delete(f'/api/messages/{message}').status_code == 200
    assert client.get(f'/api/topics/{topic}').json()['replies'] == 0


def test_user_forbidden_foreign_message(client):
    topic = create_topic(client)
    login(client, 'moonchild')
    message = reply(client, topic)
    login(client)
    assert client.put(f'/api/messages/{message}', json={'body': 'Подмена'}).status_code == 403
    assert client.delete(f'/api/messages/{message}').status_code == 403
    assert client.delete(f'/api/topics/{topic}').status_code == 403
    assert client.get('/api/users').status_code == 403
    assert client.get(f'/api/topics/{topic}').json()['messages'][1]['body'] == 'Мой ответ'


def test_moderator(setup):
    client, app = setup
    topic = create_topic(client)
    message = reply(client, topic)
    first = client.get(f'/api/topics/{topic}').json()['messages'][0]['id']
    login(client, 'moderator')
    assert client.put(f'/api/messages/{message}', json={'body': 'Подмена'}).status_code == 403
    assert client.delete(f'/api/messages/{first}').status_code == 409
    assert client.delete(f'/api/messages/{message}').status_code == 200
    assert client.delete(f'/api/topics/{topic}').status_code == 200
    assert client.get('/api/users').status_code == 403
    with app.state.session_factory() as db:
        assert db.get(Message, first) is None
    login(client, 'admin')
    actions = [item['action'] for item in client.get('/api/audit').json()]
    assert 'message_deleted' in actions and 'topic_deleted' in actions


def test_admin_roles(setup):
    client, app = setup
    user = login(client)
    assert client.put(f"/api/users/{user['id']}/role", json={'role': 'admin'}).status_code == 403
    from fastapi.testclient import TestClient
    with TestClient(app, headers={'Origin': 'http://testserver'}) as admin:
        actor = login(admin, 'admin')
        assert admin.put(f"/api/users/{actor['id']}/role", json={'role': 'user'}).status_code == 409
        assert admin.put(f"/api/users/{user['id']}/role", json={'role': 'moderator'}).status_code == 200
        assert client.get('/api/me').json()['role'] == 'moderator'
        assert admin.put(f"/api/users/{user['id']}/role", json={'role': 'user'}).status_code == 200
    assert client.get('/api/me').json()['role'] == 'user'


def test_admin_forum(client):
    assert len(client.get('/api/categories').json()) == 8
    assert client.post('/api/topics', json={'title': 'New', 'category': 'music', 'body': 'Text'}).status_code == 401
    login(client, 'admin')
    category = client.post('/api/categories', json={'title': 'Правила', 'description': 'Общение'}).json()['id']
    assert client.put(f'/api/categories/{category}', json={'title': 'Правила 2', 'description': 'Общение'}).status_code == 200
    assert client.delete('/api/categories/music').status_code == 409
    assert client.delete(f'/api/categories/{category}').status_code == 200
    announcement = client.post('/api/announcements', json={'title': 'Новости', 'body': 'Текст'}).json()['id']
    assert client.put(f'/api/announcements/{announcement}', json={'title': 'Новости', 'body': 'Новый текст'}).status_code == 200
    assert client.get('/api/announcements').json()[0]['body'] == 'Новый текст'
    stats = client.get('/api/stats').json()
    assert sum(stats['roles'].values()) == stats['users']
    assert client.delete(f'/api/announcements/{announcement}').status_code == 200


def test_safe_logs(client):
    output = io.StringIO()
    handler = logging.StreamHandler(output)
    logger.addHandler(handler)
    try:
        register(client)
        register(client)
        register(client, 'weak', 'PRIVATE_BAD_PASSWORD')
        text = output.getvalue()
        for event in ['registration_success', 'registration_duplicate', 'validation_failed']:
            assert event in text
        assert PASSWORD not in text and 'PRIVATE_BAD_PASSWORD' not in text
    finally:
        logger.removeHandler(handler)
