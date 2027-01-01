
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Settings for the application."""
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str
    redis_url: str = "redis://localhost:6379/0"
    s3_endpoint: str = "http://localhost:8333"
    s3_key: str
    s3_secret: str
    bucket: str = "claims-raw"
    api_key: str
    max_file_mb: int = 20
    max_files: int = 10
    max_pages: int = 20
    max_pixels: int = 40_000_000

settings = Settings()