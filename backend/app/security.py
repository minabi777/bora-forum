from argon2 import PasswordHasher, Type
from argon2.exceptions import VerificationError, InvalidHashError
from fastapi import HTTPException, Request, Depends
from sqlalchemy.orm import Session
from .models import User


def hasher(settings):
    return PasswordHasher(time_cost=settings.argon2_time_cost, memory_cost=settings.argon2_memory_cost,
                          parallelism=settings.argon2_parallelism, type=Type.ID)

def verify_password(settings, password, encoded):
    try:
        return hasher(settings).verify(encoded, password)
    except (VerificationError, InvalidHashError):
        return False

def get_db(request: Request):
    with request.app.state.session_factory() as session:
        yield session


def current_user(request: Request, db: Session = Depends(get_db)):
    user_id = request.session.get('user_id')
    user = db.get(User, user_id) if isinstance(user_id, int) else None
    if user is None:
        raise HTTPException(401, 'Войдите в аккаунт')
    return user


def permissions(user):
    return {p.name for p in user.role.permissions}


def require(permission):
    def check(user: User = Depends(current_user)):
        if permission not in permissions(user):
            raise HTTPException(403, 'Недостаточно прав для этого действия')
        return user
    return check
