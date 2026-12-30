from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="TM_")
    database_url: str
    redis_url: str


@lru_cache
def settings() -> Settings:
    return Settings()
