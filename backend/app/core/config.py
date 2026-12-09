from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import AliasChoices, Field

BACKEND_ENV = Path(__file__).resolve().parents[2] / ".env"

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="ORBITIQ_", env_file=BACKEND_ENV, extra="ignore")
    llm_provider: str = "none"
    llm_model: str = "gpt-4o-mini"
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    embedding_revision: str = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
    data_dir: Path = Path("backend/data")
    cors_origins: str = "http://localhost:3020,http://127.0.0.1:3020"
    retrieval_threshold: float = 0.22
    retrieval_strong_threshold: float = 0.45
    openai_api_key: str | None = Field(default=None, validation_alias=AliasChoices("OPENAI_API_KEY", "ORBITIQ_OPENAI_API_KEY"))
    gemini_api_key: str | None = Field(default=None, validation_alias=AliasChoices("GEMINI_API_KEY", "ORBITIQ_GEMINI_API_KEY"))
    groq_api_key: str | None = Field(default=None, validation_alias=AliasChoices("GROQ_API_KEY", "ORBITIQ_GROQ_API_KEY"))
    llm_max_output_tokens: int = 1024
    llm_max_concurrency: int = 2
    llm_context_char_budget: int = 24000
    llm_context_token_budget: int = 6000
    llm_timeout_seconds: float = 30.0
    def __init__(self, **values):
        super().__init__(**values)
        if "data_dir" not in values and not self.data_dir.exists():
            project_data = Path(__file__).resolve().parents[3] / "backend" / "data"
            if project_data.exists(): self.data_dir = project_data
    @property
    def origins(self) -> list[str]: return [x.strip() for x in self.cors_origins.split(",") if x.strip()]

@lru_cache
def get_settings() -> Settings: return Settings()
