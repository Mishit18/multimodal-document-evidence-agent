from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    sec_contact_email: str | None = None
    sec_user_agent_product: str = "EvidenceGraph/0.1"
    evidencegraph_env: str = "development"
    max_agent_steps: int = Field(default=8, ge=1, le=20)
    evidence_index_path: Path = Path("data/index/evidence.db")
    program_model: str | None = None
    evidence_selector_model: str | None = None
    reranker_model: str | None = None
    ollama_base_url: str = "http://127.0.0.1:11434"

    @property
    def sec_user_agent(self) -> str:
        if not self.sec_contact_email:
            raise ValueError("SEC_CONTACT_EMAIL is required for SEC network access")
        return f"{self.sec_user_agent_product} Mishit {self.sec_contact_email}"


@lru_cache
def get_settings() -> Settings:
    return Settings()
