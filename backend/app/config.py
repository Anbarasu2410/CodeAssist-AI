from pydantic_settings import BaseSettings
from typing import List


class Settings(BaseSettings):
    openai_api_key: str = ""
    openai_base_url: str = ""
    anthropic_api_key: str = ""
    mongodb_url: str = "mongodb://localhost:27017"
    mongodb_db: str = "codebase_assistant"
    redis_url: str = "redis://localhost:6379"
    vector_store: str = "chroma"  # "chroma" or "faiss"
    chroma_persist_dir: str = "./chroma_db"
    faiss_index_dir: str = "./faiss_index"
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    llm_provider: str = "openai"  # "openai" or "anthropic"
    llm_model: str = "gpt-4o"
    max_file_size_mb: int = 10
    allowed_extensions: str = ".py,.js,.ts,.jsx,.tsx,.java,.go,.rs,.cpp,.c,.h,.cs,.rb,.php,.swift,.kt,.md,.json,.yaml,.yml,.toml"
    github_token: str = ""
    cors_origins: str = "http://localhost:3000"

    @property
    def allowed_ext_list(self) -> List[str]:
        return [e.strip() for e in self.allowed_extensions.split(",")]

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",")]

    class Config:
        env_file = ".env"


settings = Settings()
