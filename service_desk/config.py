from typing import Literal
import os
from pydantic import BaseModel, Field, HttpUrl, SecretStr


class Settings(BaseModel):
    users_file: str = ""
    db_path: str = Field(default='data/service_desk.db', min_length=1)
    rag_url: HttpUrl = 'http://127.0.0.1:9991'
    rag_api_key: SecretStr = SecretStr('')
    rag_timeout: float = Field(default=25, gt=0, le=25)

    generation_confidence_threshold: float = Field(default=0.8, ge=0, le=1)
    managed_diagnostics: bool = False
    diagnostic_lookup: Literal["query", "retrieve", "local"] = "query"
    targeted_consultation: bool = False
    exact_consultation: bool = False
    local_procedures: bool = False
    semantic_quality: bool = False
    semantic_mode: Literal["QUALITY", "BALANCED", "FALLBACK"] = "QUALITY"
    semantic_input_usd_per_million: float | None = Field(default=None, ge=0)
    semantic_output_usd_per_million: float | None = Field(default=None, ge=0)
    semantic_cache_size: int = Field(default=256, ge=0, le=4096)
    semantic_cache_ttl: int = Field(default=300, ge=1, le=3600)
    generation_enabled: bool = False
    generation_key: SecretStr = SecretStr('')
    generation_timeout: float = Field(default=10, gt=0, le=15)

    @classmethod
    def from_env(cls):
        return cls(users_file=os.getenv("SERVICE_DESK_USERS_FILE", ""), db_path=os.getenv('SERVICE_DESK_DB_PATH', 'data/service_desk.db'),
                   rag_url=os.getenv('SERVICE_DESK_RAG_URL', 'http://127.0.0.1:9991'),
                   rag_api_key=os.getenv('SERVICE_DESK_RAG_API_KEY', ''),
                   rag_timeout=os.getenv('SERVICE_DESK_RAG_TIMEOUT', '25'),
                   generation_confidence_threshold=os.getenv('SERVICE_DESK_GENERATION_CONFIDENCE_THRESHOLD', '0.8'),
                   diagnostic_lookup=os.getenv("SERVICE_DESK_DIAGNOSTIC_LOOKUP", "query"),
                   local_procedures=os.getenv("SERVICE_DESK_LOCAL_PROCEDURES", "false"),
                   exact_consultation=os.getenv("SERVICE_DESK_EXACT_CONSULTATION", "false"),
                   targeted_consultation=os.getenv("SERVICE_DESK_TARGETED_CONSULTATION", "false"),
                   managed_diagnostics=os.getenv('SERVICE_DESK_MANAGED_DIAGNOSTICS', 'false'),
                   semantic_mode=os.getenv('SERVICE_DESK_SEMANTIC_MODE', 'QUALITY'),
                   semantic_input_usd_per_million=os.getenv('SERVICE_DESK_SEMANTIC_INPUT_USD_PER_MILLION') or None,
                   semantic_output_usd_per_million=os.getenv('SERVICE_DESK_SEMANTIC_OUTPUT_USD_PER_MILLION') or None,
                   semantic_cache_size=os.getenv('SERVICE_DESK_SEMANTIC_CACHE_SIZE', '256'),
                   semantic_cache_ttl=os.getenv('SERVICE_DESK_SEMANTIC_CACHE_TTL', '300'),
                   semantic_quality=os.getenv('SERVICE_DESK_SEMANTIC_QUALITY', 'false'),
                   generation_enabled=os.getenv('SERVICE_DESK_GENERATION_ENABLED', 'false'),
                   generation_key=os.getenv('SERVICE_DESK_GENERATION_KEY', ''),
                   generation_timeout=os.getenv('SERVICE_DESK_GENERATION_TIMEOUT', '10'))
