"""
Configuration management using Pydantic Settings.
Loads environment variables and provides type-safe config access.
"""
from pydantic_settings import BaseSettings
from typing import List
from functools import lru_cache


class Settings(BaseSettings):
    """Application configuration with environment variable support"""
    
    # Application
    APP_NAME: str = "PaisaFlow"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False
    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    
    # Database
    DATABASE_URL: str
    DATABASE_URL_ASYNC: str
    
    # Redis
    REDIS_URL: str
    
    # Google Cloud
    GOOGLE_APPLICATION_CREDENTIALS: str
    GCP_PROJECT_ID: str
    CLOUD_STORAGE_BUCKET: str
    UPLOAD_MAX_SIZE_MB: int = 10
    
    # ML Configuration
    MODEL_PATH: str = "./ml/saved_models/"
    MODEL_VERSION: str = "v1"
    LSTM_HIDDEN_SIZE: int = 64
    LSTM_NUM_LAYERS: int = 2
    SEQUENCE_LENGTH: int = 12
    RETRAIN_SCHEDULE_CRON: str = "0 2 * * 0"
    
    # Agent Configuration
    AGENT_CHECK_INTERVAL_HOURS: int = 6
    SHORTFALL_PREDICTION_DAYS: int = 14
    SURPLUS_THRESHOLD_PERCENTAGE: int = 15
    
    # CORS
    CORS_ORIGINS: List[str] = ["http://localhost:3000"]
    
    class Config:
        env_file = ".env"
        case_sensitive = True


@lru_cache()
def get_settings() -> Settings:
    """Returns cached settings instance"""
    return Settings()
