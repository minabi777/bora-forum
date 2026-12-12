from sqlalchemy import select
from .models import User, Role, Permission, Topic, Message
from .security import hasher

USER = {'topic:create', 'message:create', 'message:edit_own', 'message:delete_own'}
MODERATOR = USER | {'message:delete_any', 'topic:delete'}
ADMIN = MODERATOR | {'user:read', 'user:roles', 'category:manage', 'announcement:manage', 'audit:read', 'stats:read'}
ROLE_PERMISSIONS = {'user': USER, 'moderator': MODERATOR, 'admin': ADMIN}


def seed(db, settings):
    # Initialize fixed permissions and roles regardless of demo mode.
    existing = {p.name:p for p in db.scalars(select(Permission))}
    for name in sorted(set.union(*ROLE_PERMISSIONS.values())):
        if name not in existing:
            existing[name] = Permission(name=name)
            db.add(existing[name])
    roles = {r.name:r for r in db.scalars(select(Role))}
    for name, rights in ROLE_PERMISSIONS.items():
        if name not in roles:
            roles[name] = Role(name=name)
            db.add(roles[name])
        roles[name].permissions = [existing[p] for p in sorted(rights)]
    db.commit()
    if not settings.demo_seed:
        return
    if not settings.demo_password or len(settings.demo_password)<8:
        raise ValueError('DEMO_PASSWORD must be configured')
    # Seed once, not every restart (including after a user deletes all topics).
    if db.scalar(select(User.id).where(User.login=='admin')):
        return
    demo = {}
    for login,role in [('admin','admin'),('moderator','moderator'),('user','user'),('moonchild','user'),('purplemoon','user'),('seoulmate','user'),('borahae','user'),('springday','user'),('mikrokosmos','user')]:
        u=db.scalar(select(User).where(User.login==login))
        if not u:
            u=User(login=login,password_hash=hasher(settings).hash(settings.demo_password),role=roles[role])
            db.add(u)
        demo[login]=u
    db.flush()
    examples = [
        ('music','Какая песня сделала вас ARMY?','moonchild','У меня это была Spring Day. А с какой песни началось ваше знакомство с BTS?'),
        ('music','Обсуждаем альбом Love Yourself: Tear','purplemoon','Какой трек с этого альбома вы чаще всего слушаете?'),
        ('bts','Ваш любимый эпизод Run BTS!','seoulmate','Давайте соберём список любимых выпусков.'),
        ('army','Давайте знакомиться','borahae','Расскажите немного о себе и о том, как вы стали ARMY.'),
        ('solo','Любимые сольные треки участников','springday','Какие сольные песни вы можете слушать на повторе?'),
        ('concerts','Какие песни вы мечтаете услышать вживую?','mikrokosmos','Поделитесь своим идеальным сет-листом.'),
        ('news','Обсуждаем новости и слухи','purplemoon','Давайте отличать подтверждённые новости от слухов и указывать источники.'),
        ('life','Увлечения участников','moonchild','Какие хобби участников из публичных интервью вам запомнились?'),
        ('art','Делимся идеями для фан-арта','borahae','Какие образы из клипов вдохновляют вас на творчество?'),
    ]
    for category,title,login,body in reversed(examples):
        t=Topic(title=title,category=category,author_id=demo[login].id)
        db.add(t)
        db.flush()
        db.add(Message(topic_id=t.id,author_id=demo[login].id,body=body))
        if login=='moonchild' and category=='music':
            db.add_all([Message(topic_id=t.id,author_id=demo['purplemoon'].id,body='Black Swan! До сих пор одна из моих любимых песен и хореографий.'),Message(topic_id=t.id,author_id=demo['moderator'].id,body='А у меня Blood Sweat & Tears. Клип сразу запомнился.')])
    db.commit()
