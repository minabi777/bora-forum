from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field, model_validator

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file='.env', extra='ignore')
    database_url: str = 'sqlite:///./local.db'
    hash_scheme: str = 'argon2id'
    secret_key: str = ''
    app_env: str = 'development'
    port: int = 8000
    argon2_time_cost: int = Field(3, ge=1)
    argon2_memory_cost: int = Field(65536, ge=8192)
    argon2_parallelism: int = Field(4, ge=1)
    session_minutes: int = Field(60, ge=1)
    frontend_port: int = 8080
    app_origin: str = ''
    demo_seed: bool = False
    demo_password: str = ''
    @model_validator(mode='after')
    def validate_settings(self):
        if self.hash_scheme != 'argon2id':
            raise ValueError('Only argon2id is supported')
        if len(self.secret_key) < 32:
            raise ValueError('SECRET_KEY must be at least 32 characters')
        if self.app_env == 'production' and self.demo_seed:
            raise ValueError('Demo seed is forbidden in production')
        return self
