from functools import lru_cache
from pathlib import Path

from pydantic import AliasChoices, Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="PASITO_", env_file=".env", extra="ignore", populate_by_name=True
    )

    env: str = "development"
    database_url: str = Field(
        default="postgresql+psycopg://pasito@127.0.0.1:5432/pasito",
        validation_alias=AliasChoices("PASITO_DATABASE_URL", "DATABASE_URL"),
    )
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"
    ai_provider: str = "gemini"
    gemini_model: str = "gemini-4-hydrogen"
    google_api_key: SecretStr | None = Field(
        default=None, validation_alias="GOOGLE_API_KEY"
    )
    google_embedding_model: str = Field(
        default="gemini-embedding-001", validation_alias="GOOGLE_EMBEDDING_MODEL"
    )
    google_embedding_dimensions: int = Field(
        default=1536, ge=1, le=2000, validation_alias="GOOGLE_EMBEDDING_DIMENSIONS"
    )
    vector_collection_name: str = Field(
        default="lectoria_literacy_evidence", validation_alias="VECTOR_COLLECTION_NAME"
    )
    rag_top_k: int = Field(default=5, ge=1, le=50, validation_alias="RAG_TOP_K")
    rag_ingest_batch_size: int = Field(
        default=5, ge=1, le=100, validation_alias="RAG_INGEST_BATCH_SIZE"
    )
    langsmith_tracing: bool = False
    langsmith_project: str = "pasito-dev"
    temp_dir: Path = Path("./tmp")
    evidence_dir: Path = Path("./data/uploads")
    worksheet_dir: Path = Path("./data/worksheets")
    worksheet_timeout_seconds: int = Field(default=120, ge=10, le=180)
    max_evidence_bytes: int = Field(default=10 * 1024 * 1024, gt=0)

    @field_validator("env")
    @classmethod
    def validate_env(cls, value: str) -> str:
        if value not in {"development", "test", "production"}:
            raise ValueError("env must be development, test, or production")
        return value

    @property
    def allowed_origins(self) -> list[str]:
        return [
            origin.strip() for origin in self.cors_origins.split(",") if origin.strip()
        ]


@lru_cache
def get_settings() -> Settings:
    return Settings()
