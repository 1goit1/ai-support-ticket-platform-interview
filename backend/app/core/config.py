from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "postgresql://postgres:postgres@postgres:5432/support_db"
    jwt_secret_key: str = "change_me_for_local_demo"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 1440

    dashscope_api_key: str = ""
    qwen_model: str = "qwen3.5-plus"
    embedding_provider: str = "dashscope"
    embedding_model: str = "text-embedding-v3"
    embedding_dimension: int = 1024
    embedding_batch_size: int = 10
    embedding_fallback_to_hash: bool = True

    chroma_dir: str = "./data/chroma"
    upload_dir: str = "./data/uploads"
    backend_cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    model_config = SettingsConfigDict(env_file=(".env", "../.env"), env_file_encoding="utf-8")

    @property
    def cors_origins(self) -> list[str]:
        return [item.strip() for item in self.backend_cors_origins.split(",") if item.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
