import os
import pytest
from fastapi.testclient import TestClient
from alembic import command
from alembic.config import Config
from app.config import Settings
from app.database import make_engine
from app.main import create_app


@pytest.fixture
def setup(tmp_path, monkeypatch):
    url = os.getenv('TEST_DATABASE_URL', f'sqlite:///{tmp_path}/test.db')
    if os.getenv('TEST_DATABASE_URL') and (
        url == os.getenv('DATABASE_URL') or not url.rsplit('/', 1)[-1].startswith('bora_test')
    ):
        pytest.fail('Use a separate disposable bora_test database')
    settings = Settings(
        database_url=url,
        secret_key='test-only-secret-key-at-least-32-chars',
        app_env='test',
        app_origin='http://testserver',
        argon2_time_cost=1,
        argon2_memory_cost=8192,
        argon2_parallelism=1,
        demo_seed=True,
        demo_password='TestOnly!123',
    )
    monkeypatch.setenv('DATABASE_URL', url)
    monkeypatch.setenv('SECRET_KEY', settings.secret_key)
    engine = make_engine(url)
    cfg = Config('alembic.ini')
    if os.getenv('TEST_DATABASE_URL'):
        command.downgrade(cfg, 'base')
    command.upgrade(cfg, 'head')
    app = create_app(settings, engine)
    try:
        with TestClient(app, headers={'Origin': 'http://testserver'}) as client:
            yield client, app
    finally:
        engine.dispose()
        if os.getenv('TEST_DATABASE_URL'):
            command.downgrade(cfg, 'base')


@pytest.fixture
def client(setup):
    return setup[0]


def login(client, name='user', password='TestOnly!123'):
    response = client.post('/api/login', json={'login': name, 'password': password})
    assert response.status_code == 200, response.text
    return response.json()
