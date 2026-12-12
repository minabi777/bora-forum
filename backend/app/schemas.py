import re
from datetime import datetime
from pydantic import BaseModel, Field, field_validator, model_validator, ConfigDict

class Input(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=False)

class Credentials(Input):
    login: str = Field(min_length=3, max_length=32)
    password: str = Field(min_length=1, max_length=256)

class Register(Credentials):
    @field_validator('login')
    @classmethod
    def valid_login(cls, v):
        if not re.fullmatch(r'[A-Za-z0-9._-]{3,32}', v):
            raise ValueError('Логин: 3–32 символа, латиница, цифры, точка, дефис или подчёркивание')
        return v
    @field_validator('password')
    @classmethod
    def valid_password(cls, v):
        if len(v) < 8 or not any(c.isupper() for c in v) or not any(c.islower() for c in v) or not any(c.isdigit() for c in v) or not any(not c.isalnum() and not c.isspace() for c in v):
            raise ValueError('Пароль: минимум 8 символов, заглавная и строчная буквы, цифра и спецсимвол')
        return v

from typing import Literal


class MessageInput(Input):
    body: str = Field(min_length=1, max_length=5000)
    @field_validator('body')
    @classmethod
    def clean_body(cls, v):
        if not v.strip():
            raise ValueError('Введите текст сообщения')
        return v.strip()

class TopicInput(MessageInput):
    title: str = Field(min_length=3, max_length=150)
    category: str = Field(min_length=1, max_length=32)
    @field_validator('title')
    @classmethod
    def clean_title(cls,v):
        if len(v.strip()) < 3:
            raise ValueError('Название темы: минимум 3 символа')
        return v.strip()
class RoleInput(Input):
    role: Literal['user','moderator','admin']


class CategoryInput(Input):
    title: str = Field(min_length=1, max_length=80)
    description: str = Field(min_length=1, max_length=300)
    @field_validator('title', 'description')
    @classmethod
    def clean(cls, v):
        if not v.strip():
            raise ValueError('Заполните все поля категории')
        return v.strip()

class AnnouncementInput(MessageInput):
    title: str = Field(min_length=1, max_length=150)
    @field_validator('title')
    @classmethod
    def clean_title(cls, v):
        if not v.strip():
            raise ValueError('Введите заголовок объявления')
        return v.strip()
