import logging
import json
from uuid import uuid4
from datetime import datetime, timezone
from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.middleware.sessions import SessionMiddleware
from sqlalchemy import select, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from .config import Settings
from .database import make_engine, make_session_factory
from .models import User, Role, Topic, Message, Category, Announcement, ModerationEvent
from .schemas import Register, Credentials, TopicInput, MessageInput, RoleInput, CategoryInput, AnnouncementInput
from .security import get_db, current_user, require, permissions, hasher, verify_password
from .seed import seed

# Structured logs contain only explicitly selected fields, never request bodies.
logger = logging.getLogger('bora')
logger.setLevel(logging.INFO)
if not logger.handlers:
    logger.addHandler(logging.StreamHandler())
logger.propagate = False


def log(level, event, **fields):
    logger.log(level, json.dumps({
        'timestamp': datetime.now(timezone.utc).isoformat(),
        'level': logging.getLevelName(level),
        'event': event,
        **fields,
    }, ensure_ascii=False))


def utc(dt):
    return (dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)).isoformat()

def user_view(u):
    return {'id':u.id,'login':u.login,'role':u.role.name,'permissions':sorted(permissions(u))}

def get_or_404(db, model, id):
    obj=db.get(model,id)
    if obj is None:
        raise HTTPException(404,'Запись не найдена')
    return obj

def topic_view(t, count):
    return {'id':t.id,'title':t.title,'category':t.category,'author':t.author.login,'author_id':t.author_id,'created_at':utc(t.created_at),'replies':max(0,count-1)}

def message_view(m, first):
    return {'id':m.id,'author':m.author.login,'author_id':m.author_id,'role':m.author.role.name,'body':m.body,'created_at':utc(m.created_at),'edited_at':utc(m.edited_at) if m.edited_at else None,'first':m.id==first}

def category_view(c):
    return {'id':c.id,'title':c.title,'description':c.description}

def announcement_view(a):
    return {'id':a.id,'title':a.title,'body':a.body,'created_at':utc(a.created_at)}

def commit_category(db):
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409,'Категория с таким названием уже существует')

def audit_delete(db,u,action,target_id,topic,author):
    # Store immutable identifiers and labels, not passwords or deleted message bodies.
    db.add(ModerationEvent(actor_login=u.login,actor_roles=u.role.name,action=action,target_id=target_id,topic_id=topic.id,topic_title=topic.title,target_author=author))

def create_app(settings=None, engine=None):
    settings = settings or Settings()
    engine = engine or make_engine(settings.database_url)
    factory = make_session_factory(engine)
    @asynccontextmanager
    async def lifespan(app):
        with factory() as db:
            seed(db,settings)
        yield
    app = FastAPI(title='BORA — BTS Fan Community',version='1.0.0',lifespan=lifespan,docs_url='/api/docs',openapi_url='/api/openapi.json',redoc_url=None)
    app.add_middleware(
        SessionMiddleware,
        secret_key=settings.secret_key,
        session_cookie='bora_session',
        same_site='strict',
        max_age=settings.session_minutes * 60,
        https_only=settings.app_env == 'production',
    )
    # Only the forum's own origin may send requests that change data.
    origins = {settings.app_origin} if settings.app_origin else {
        f'http://localhost:{settings.frontend_port}',
        f'http://127.0.0.1:{settings.frontend_port}',
    }

    @app.middleware('http')
    async def csrf(request: Request, call_next):
        if request.method not in {'GET', 'HEAD', 'OPTIONS'}:
            if request.headers.get('origin') not in origins:
                return JSONResponse(status_code=403, content={'detail': 'Недопустимый источник запроса'})
        return await call_next(request)

    app.state.settings=settings
    app.state.session_factory=factory
    @app.exception_handler(RequestValidationError)
    async def validation(request:Request, exc:RequestValidationError):
        # Never log or return error.input, request body or validator context.
        log(logging.ERROR,'validation_failed',error_count=len(exc.errors()))
        messages=[]
        for e in exc.errors():
            field=str(e['loc'][-1])
            msg=e['msg'].removeprefix('Value error, ') if e['type']=='value_error' else 'Проверьте значение поля'
            if field=='login':
                msg='Логин: 3–32 символа, латиница, цифры, точка, дефис или подчёркивание'
            elif field=='password':
                msg='Пароль: минимум 8 символов, заглавная и строчная буквы, цифра и спецсимвол'
            elif e['type']=='extra_forbidden':
                msg='Недопустимое поле запроса'
            messages.append(msg)
        return JSONResponse(status_code=422,content={'detail':'; '.join(dict.fromkeys(messages))})
    @app.exception_handler(Exception)
    async def unexpected(request:Request, exc:Exception):
        log(logging.ERROR,'internal_error',error_type=type(exc).__name__)
        return JSONResponse(status_code=500,content={'detail':'Внутренняя ошибка сервера'})
    @app.get('/api/health')
    def health(db:Session=Depends(get_db)):
        db.execute(select(1))
        return {'status':'ok'}
    @app.post('/api/register',status_code=201)
    def register(data:Register,db:Session=Depends(get_db)):
        if db.scalar(select(User.id).where(User.login==data.login)):
            log(logging.INFO,'registration_duplicate')
            raise HTTPException(409,'Логин уже занят')
        role=db.scalar(select(Role).where(Role.name=='user'))
        u=User(login=data.login,password_hash=hasher(settings).hash(data.password),role=role)
        db.add(u)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            log(logging.INFO,'registration_duplicate')
            raise HTTPException(409,'Логин уже занят')
        log(logging.INFO,'registration_success',user_id=u.id)
        return {'message':'Пользователь создан. Теперь можно войти.'}
    @app.post('/api/login')
    def login(data:Credentials,request:Request,db:Session=Depends(get_db)):
        u=db.scalar(select(User).where(User.login==data.login))
        if not u or not verify_password(settings,data.password,u.password_hash):
            log(logging.INFO,'login_failed')
            raise HTTPException(401,'Неверный логин или пароль')
        request.session.clear()
        request.session['user_id'] = u.id
        return user_view(u)

    @app.post('/api/logout')
    def logout(request: Request):
        request.session.clear()
        return {'message': 'Вы вышли из аккаунта'}

    @app.get('/api/me')
    def me(u=Depends(current_user)):
        return user_view(u)
    @app.get('/api/categories')
    def categories(db:Session=Depends(get_db)):
        return [category_view(c) for c in db.scalars(select(Category).order_by(Category.position, Category.id))]

    @app.get('/api/topics')
    def topics(category: str | None=None, db:Session=Depends(get_db)):
        counts=select(Message.topic_id,func.count().label('n')).group_by(Message.topic_id).subquery()
        query=select(Topic,func.coalesce(counts.c.n,0)).outerjoin(counts,counts.c.topic_id==Topic.id).order_by(Topic.created_at.desc(),Topic.id.desc())
        if category is not None:
            query=query.where(Topic.category==category)
        return [topic_view(t,n) for t,n in db.execute(query)]

    @app.get('/api/topics/{id}')
    def topic(id:int, db:Session=Depends(get_db)):
        t=get_or_404(db,Topic,id)
        messages=list(db.scalars(select(Message).where(Message.topic_id==id).order_by(Message.id)))
        return {**topic_view(t,len(messages)), 'messages':[message_view(m,messages[0].id) for m in messages]}

    @app.post('/api/topics',status_code=201)
    def create_topic(data:TopicInput,u=Depends(require('topic:create')),db:Session=Depends(get_db)):
        if not db.get(Category,data.category):
            raise HTTPException(422,'Выберите существующую категорию')
        t=Topic(title=data.title,category=data.category,author_id=u.id)
        db.add(t)
        db.flush()
        db.add(Message(topic_id=t.id,author_id=u.id,body=data.body))
        db.commit()
        return {'id':t.id}

    @app.post('/api/topics/{id}/messages',status_code=201)
    def reply(id:int,data:MessageInput,u=Depends(require('message:create')),db:Session=Depends(get_db)):
        get_or_404(db,Topic,id)
        m=Message(topic_id=id,author_id=u.id,body=data.body)
        db.add(m)
        db.commit()
        return {'id':m.id}

    def message_access(db,id,u,action):
        rights=permissions(u)
        m=get_or_404(db,Message,id)
        allowed_own = m.author_id==u.id and 'message:'+action+'_own' in rights
        allowed_any = action=='delete' and 'message:delete_any' in rights
        if not (allowed_own or allowed_any):
            raise HTTPException(403,'Недостаточно прав для этого действия')
        return m

    @app.put('/api/messages/{id}')
    def edit_message(id:int,data:MessageInput,u=Depends(current_user),db:Session=Depends(get_db)):
        m=message_access(db,id,u,'edit')
        m.body=data.body
        m.edited_at=datetime.now(timezone.utc)
        db.commit()
        return {'message':'Сообщение изменено'}

    @app.delete('/api/messages/{id}')
    def delete_message(id:int,u=Depends(current_user),db:Session=Depends(get_db)):
        m=message_access(db,id,u,'delete')
        first=db.scalar(select(func.min(Message.id)).where(Message.topic_id==m.topic_id))
        if m.id==first:
            raise HTTPException(409,'Первое сообщение можно удалить только вместе с темой')
        if 'message:delete_any' in permissions(u):
            audit_delete(db,u,'message_deleted',m.id,m.topic,m.author.login)
        db.delete(m)
        db.commit()
        return {'message':'Сообщение удалено'}

    @app.delete('/api/topics/{id}')
    def delete_topic(id:int,u=Depends(require('topic:delete')),db:Session=Depends(get_db)):
        t=get_or_404(db,Topic,id)
        audit_delete(db,u,'topic_deleted',t.id,t,t.author.login)
        db.delete(t)
        db.commit()
        return {'message':'Тема удалена'}

    @app.get('/api/users')
    def users(u=Depends(require('user:read')),db:Session=Depends(get_db)):
        return [user_view(x) for x in db.scalars(select(User).order_by(User.id))]

    @app.put('/api/users/{id}/role')
    def set_role(id:int,data:RoleInput,u=Depends(require('user:roles')),db:Session=Depends(get_db)):
        if id==u.id and data.role!='admin':
            raise HTTPException(409,'Нельзя снять собственную роль администратора')
        target=get_or_404(db,User,id)
        target.role=db.scalar(select(Role).where(Role.name==data.role))
        db.commit()
        log(logging.INFO,'role_changed',actor_id=u.id,user_id=id,role=data.role)
        return user_view(target)
    @app.post('/api/categories',status_code=201)
    def create_category(data:CategoryInput,u=Depends(require('category:manage')),db:Session=Depends(get_db)):
        c=Category(id=uuid4().hex,title=data.title,description=data.description,position=(db.scalar(select(func.max(Category.position))) or 0)+1)
        db.add(c)
        commit_category(db)
        return category_view(c)

    @app.put('/api/categories/{id}')
    def update_category(id:str,data:CategoryInput,u=Depends(require('category:manage')),db:Session=Depends(get_db)):
        c=get_or_404(db,Category,id)
        c.title=data.title
        c.description=data.description
        commit_category(db)
        return category_view(c)

    @app.delete('/api/categories/{id}')
    def delete_category(id:str,u=Depends(require('category:manage')),db:Session=Depends(get_db)):
        c=get_or_404(db,Category,id)
        if db.scalar(select(Topic.id).where(Topic.category==id).limit(1)) is not None:
            raise HTTPException(409,'Нельзя удалить категорию, в которой есть темы')
        db.delete(c)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            raise HTTPException(409,'Нельзя удалить категорию, в которой есть темы')
        return {'message':'Категория удалена'}

    @app.get('/api/announcements')
    def announcements(db:Session=Depends(get_db)):
        return [announcement_view(a) for a in db.scalars(select(Announcement).order_by(Announcement.created_at.desc(),Announcement.id.desc()))]

    @app.post('/api/announcements',status_code=201)
    def create_announcement(data:AnnouncementInput,u=Depends(require('announcement:manage')),db:Session=Depends(get_db)):
        a=Announcement(title=data.title,body=data.body)
        db.add(a)
        db.commit()
        return announcement_view(a)

    @app.put('/api/announcements/{id}')
    def edit_announcement(id:int,data:AnnouncementInput,u=Depends(require('announcement:manage')),db:Session=Depends(get_db)):
        a=get_or_404(db,Announcement,id)
        a.title=data.title
        a.body=data.body
        db.commit()
        return announcement_view(a)

    @app.delete('/api/announcements/{id}')
    def delete_announcement(id:int,u=Depends(require('announcement:manage')),db:Session=Depends(get_db)):
        db.delete(get_or_404(db,Announcement,id))
        db.commit()
        return {'message':'Объявление удалено'}

    @app.get('/api/audit')
    def audit(u=Depends(require('audit:read')),db:Session=Depends(get_db)):
        return [{'id':e.id,'actor_login':e.actor_login,'actor_roles':e.actor_roles.split(','),'action':e.action,'target_id':e.target_id,'topic_id':e.topic_id,'topic_title':e.topic_title,'target_author':e.target_author,'created_at':utc(e.created_at)} for e in db.scalars(select(ModerationEvent).order_by(ModerationEvent.id.desc()))]

    @app.get('/api/stats')
    def stats(u=Depends(require('stats:read')),db:Session=Depends(get_db)):
        def count(model):
            return db.scalar(select(func.count()).select_from(model))
        role_counts={name:n for name,n in db.execute(select(Role.name,func.count(User.id)).outerjoin(User,User.role_id==Role.id).group_by(Role.name))}
        return {'users':count(User),'topics':count(Topic),'messages':count(Message),'categories':count(Category),'announcements':count(Announcement),'moderation_events':count(ModerationEvent),'roles':role_counts}
    return app
