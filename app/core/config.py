# preprocess_service/app/core/config.py
from pydantic_settings import BaseSettings, SettingsConfigDict
from dotenv import load_dotenv
from functools import lru_cache
import os
from typing import Dict, List, Optional

possible_env_paths = [
    '.env',
    os.path.join(os.path.dirname(__file__), '..', '..', '.env')
]
loaded_env_path = None
for path_option in possible_env_paths:
    if os.path.exists(path_option):
        load_dotenv(dotenv_path=path_option, override=True)
        loaded_env_path = os.path.abspath(path_option)
        break

if loaded_env_path:
    print(f"CONFIG.PY: Loaded .env from: {loaded_env_path}")
else:
    print("CONFIG.PY: .env file not found in typical locations. Relying on environment variables.")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file='.env',
        env_file_encoding='utf-8',
        extra='ignore'
    )

    DATABASE_URL: str

    CELERY_BROKER_URL: str
    CELERY_RESULT_BACKEND: Optional[str] = None

    RABBITMQ_HOST: str
    RABBITMQ_USER: str
    RABBITMQ_PASSWORD: str
    RABBITMQ_PREPROCESS_TRIGGER_QUEUE: str = "preprocess_trigger_queue"
    RABBITMQ_PREPROCESS_NOTIFICATION_QUEUE: str = "preprocess_notification_queue"
    RABBITMQ_GENERATION_STATUS_QUEUE: str = "generation_status_queue" # Nova fila para status

    OPENAI_API_KEY: Optional[str] = None
    GEMINI_API_KEY: Optional[str] = None
    CHOSEN_LLM: str = "openai"
    OPENAI_MODEL: str = "gpt-4-turbo"
    GEMINI_MODEL: str = "gemini-pro"
    TEMPERATURE: float = 0.0
    MAX_TOKENS: int = 8000
    TOP_P: float = 0.95

    # Configurações de Chunking
    CHUNK_SIZE: int = 450
    CHUNK_OVERLAP: int = 30
    TOKENIZER_NAME: str = "cl100k_base"

    # Configurações de Tokens - PADRONIZADAS
    # Detecção de Épicos
    MAX_TOKENS_INPUT_DETECTION: int = 4000      # Limite de input para detecção
    MAX_TOKENS_OUTPUT_DETECTION: int = 1800     # Limite de output para detecção
    
    # Enriquecimento de Épicos  
    MAX_TOKENS_INPUT_ENRICHMENT: int = 4000     # Limite de input para enriquecimento
    MAX_TOKENS_OUTPUT_ENRICHMENT: int = 2000    # Limite de output para enriquecimento
    
    # Orquestração (Features, User Stories, etc.)
    MAX_TOKENS_INPUT_ORCHESTRATION: int = 3500  # Limite de input para orquestração
    MAX_TOKENS_OUTPUT_ORCHESTRATION: int = 4000 # Limite de output para orquestração (aumentado para user stories)
    
    # Configuração Global (para compatibilidade)
    MAX_TOKENS_LLM_OUTPUT: int = 3000           # Output global padrão

    # --- Novas Configurações ---
    # Batching para Enriquecimento
    MAX_CHUNKS_PER_ENRICHMENT_BATCH: int = 2

    OPENAI_GPT35_INPUT_COST_PER_MILLION: float = 0.50
    OPENAI_GPT35_OUTPUT_COST_PER_MILLION: float = 1.50

    ANONYMIZATION_ENABLED: bool = True
    SPACY_MODEL_PT: str = "pt_core_news_lg"
    SUPPORTED_LANGUAGES: List[str] = ["pt"]

    # Authentication settings
    SECRET_KEY: str = "your-secret-key-change-in-production"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    ALGORITHM: str = "HS256"

    # Cache settings
    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6379
    REDIS_DB: int = 0
    REDIS_PASSWORD: Optional[str] = None
    CACHE_DEFAULT_EXPIRE: int = 3600  # 1 hour

    # Rate limiting settings
    RATE_LIMIT_STRICT: int = 5
    RATE_LIMIT_NORMAL: int = 20
    RATE_LIMIT_RELAXED: int = 100
    RATE_LIMIT_ESTIMATION: int = 10
    RATE_LIMIT_TRIGGER: int = 5
    RATE_LIMIT_WINDOW: int = 60  # seconds

    # API Main settings
    API_MAIN_BASE_URL: str = "http://localhost:8000"
    API_MAIN_TIMEOUT: int = 30
    API_MAIN_RETRY_ATTEMPTS: int = 3
    API_MAIN_RETRY_DELAY: int = 1

    # Circuit breaker settings
    CIRCUIT_BREAKER_FAILURE_THRESHOLD: int = 5
    CIRCUIT_BREAKER_RECOVERY_TIMEOUT: int = 60
    CIRCUIT_BREAKER_EXPECTED_EXCEPTIONS: List[str] = ["RequestError", "TimeoutError"]

    # Logging settings
    LOG_LEVEL: str = "INFO"
    LOG_FORMAT: str = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    LOG_FILE: Optional[str] = None

    # Security settings
    CORS_ORIGINS: List[str] = ["*"]
    CORS_ALLOW_CREDENTIALS: bool = True
    CORS_ALLOW_METHODS: List[str] = ["*"]
    CORS_ALLOW_HEADERS: List[str] = ["*"]

    @property
    def SPACY_MODELS(self) -> Dict[str, str]:
        models = {}
        if hasattr(self, 'SPACY_MODEL_PT') and self.SPACY_MODEL_PT:
            models["pt"] = self.SPACY_MODEL_PT
        # Adicionar outros idiomas aqui se/quando reabilitados
        # if hasattr(self, 'SPACY_MODEL_EN') and self.SPACY_MODEL_EN:
        #     models["en"] = self.SPACY_MODEL_EN
        # if hasattr(self, 'SPACY_MODEL_ES') and self.SPACY_MODEL_ES:
        #     models["es"] = self.SPACY_MODEL_ES
        return models


# Cachear a instância de settings
@lru_cache()
def get_settings() -> Settings:
    print("CONFIG.PY: Initializing Settings object...")
    try:
        s = Settings()
        print(f"CONFIG.PY: DATABASE_URL from loaded Settings: {s.DATABASE_URL[:20]}...")
        return s
    except Exception as e:
        print(f"CONFIG.PY: Error initializing Settings: {e}", exc_info=True)
        raise

settings = get_settings()
