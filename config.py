from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    # Database
    DB_HOST: str = "localhost"
    DB_PORT: int = 3306
    DB_USER: str = "root"
    DB_PASSWORD: str
    DB_NAME: str = "human_anatomy"

    # Tables
    TABLE_NODES_MALE: str = "nodes_male"
    TABLE_NODES_FEMALE: str = "nodes_female"
    TABLE_EDGES_MALE: str = "edges_male"
    TABLE_EDGES_FEMALE: str = "edges_female"
    TABLE_ORGAN_SYSTEM: str = "organ_system"

    # Ollama / OpenBioLLM
    OLLAMA_BASE_URL: str = "http://100.127.39.40:11434"
    OLLAMA_MODEL: str = "koesn/llama3-openbiollm-8b"
    OLLAMA_TIMEOUT: int = 120

    # API
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8000
    DEBUG: bool = False

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


@lru_cache()
def get_settings() -> Settings:
    return Settings()