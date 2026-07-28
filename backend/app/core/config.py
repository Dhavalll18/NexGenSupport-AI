from pydantic_settings import BaseSettings
from typing import List, Annotated, Any, Literal
from loguru import logger
import sys
import secrets
import os

from pydantic import AnyUrl, BeforeValidator


def parse_cors(v: Any) -> list[str] | str:
    if isinstance(v, str) and not v.startswith("["):
        return [i.strip() for i in v.split(",")]
    elif isinstance(v, list | str):
        return v
    raise ValueError(v)


class Settings(BaseSettings):

    API_VERSION: str = "v1"
    API_V1_STR: str = f"/api/{API_VERSION}"
    PROJECT_NAME: str = "NexGenSupport AI"

    SECRET_KEY_ACCESS_API: str = "super_secret_jwt_key_nexgensupport_ai_2026"

    DB_HOST: str = "localhost"
    DB_PORT: str = "5432"
    DB_NAME: str = "nexgensupport_db"
    DB_PASS: str = "postgres"
    DB_USER: str = "postgres"

    # OpenAI & Google Gemini API Keys
    OPENAI_API_KEY: str = ""
    OPENAI_ORGANIZATION: str = ""
    GEMINI_API_KEY: str = ""
    GOOGLE_API_KEY: str = ""

    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 8

    FIRST_SUPERUSER: str = "admin@nexgensupport.ai"
    FIRST_SUPERUSER_PASSWORD: str = "AdminSecurePassword123!"

    @property
    def ASYNC_DATABASE_URI(self) -> str:
        return f"postgresql+asyncpg://{self.DB_USER}:{self.DB_PASS}@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}"

    @property
    def SYNC_DATABASE_URI(self) -> str:
        return f"postgresql+psycopg2://{self.DB_USER}:{self.DB_PASS}@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}"

    class Config:
        env_file = ".env"
        extra = "ignore"


class LogConfig:
    LOGGING_LEVEL = "DEBUG"
    LOGGING_FORMAT = "<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level}</level> | <level>{message}</level>"

    @staticmethod
    def configure_logging():
        logger.remove()
        logger.add(
            sys.stderr, format=LogConfig.LOGGING_FORMAT, level=LogConfig.LOGGING_LEVEL
        )


LogConfig.configure_logging()

settings = Settings()
