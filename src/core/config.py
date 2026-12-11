import os
from typing import List
from pydantic import BaseModel


class Settings(BaseModel):
    PROJECT_NAME: str = "Accounting AI Platform"
    API_PREFIX: str = "/api/v1"
    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./accounting_platform.db")
    DEFAULT_JURISDICTION: str = os.getenv("DEFAULT_JURISDICTION", "US")  # 'US' or 'IN'
    MIN_CONFIDENCE_THRESHOLD: float = 0.90
    MOCK_LLM_MODE: bool = os.getenv("MOCK_LLM_MODE", "true").lower() in ("true", "1", "yes")
    ALLOWED_ORIGINS: List[str] = [
        o.strip()
        for o in os.getenv("CORS_ORIGINS", "http://localhost:8000,http://127.0.0.1:8000").split(",")
        if o.strip()
    ]


settings = Settings()
