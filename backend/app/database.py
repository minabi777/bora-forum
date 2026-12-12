from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

def make_engine(url):
    kwargs = {'connect_args': {'check_same_thread': False}} if url.startswith('sqlite') else {}
    engine = create_engine(url, pool_pre_ping=True, hide_parameters=True, **kwargs)
    if url.startswith('sqlite'):
        @event.listens_for(engine, 'connect')
        def fk(conn, _):
            conn.execute('PRAGMA foreign_keys=ON')
    return engine

def make_session_factory(engine):
    return sessionmaker(bind=engine, expire_on_commit=False)
