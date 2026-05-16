"""
RideHub Configuration Settings
Uses pydantic-settings for environment variable management
"""
from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    # MongoDB Atlas
    MONGODB_URL: str = "mongodb+srv://<user>:<password>@cluster0.mongodb.net/ridehub?retryWrites=true&w=majority"
    DATABASE_NAME: str = "ridehub"

    # JWT
    SECRET_KEY: str = "your-super-secret-key-change-in-production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24  # 24 hours

    # App
    APP_NAME: str = "RideHub"
    DEBUG: bool = True
    API_VERSION: str = "v1"

    class Config:
        env_file = ".env"
        case_sensitive = True


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
