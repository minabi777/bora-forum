from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text


def test_initial_migration(tmp_path, monkeypatch):
    url = f'sqlite:///{tmp_path}/migration.db'

    monkeypatch.setenv('DATABASE_URL', url)
    monkeypatch.setenv(
        'SECRET_KEY',
        'migration-test-secret-at-least-32-chars'
    )

    cfg = Config('alembic.ini')
    command.upgrade(cfg, 'head')

    engine = create_engine(url)

    expected_tables = {
        'users',
        'roles',
        'permissions',
        'role_permissions',
        'topics',
        'messages',
        'categories',
        'announcements',
        'moderation_events',
        'alembic_version'
    }

    assert expected_tables.issubset(
        set(inspect(engine).get_table_names())
    )

    columns = {
        column['name']
        for column in inspect(engine).get_columns('users')
    }

    assert 'role_id' in columns
    assert 'password_hash' in columns
    assert 'user_roles' not in inspect(engine).get_table_names()

    with engine.connect() as db:
        assert db.scalar(
            text('SELECT COUNT(*) FROM categories')
        ) == 8

        assert db.scalar(
            text('SELECT version_num FROM alembic_version')
        ) == '001'

    engine.dispose()
