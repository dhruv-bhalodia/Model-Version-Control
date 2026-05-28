from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="MLVC_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Required
    database_url: str = "postgresql://mlvc:localpass@localhost:5432/mlvc"
    s3_bucket: str = "mlvc-local-dev"
    api_key: str = "dev-api-key-change-in-production"

    # Optional with defaults
    redis_url: str = "redis://localhost:6379"
    kafka_bootstrap_servers: str = "localhost:9092"
    gemini_api_key: str = ""
    gemini_model: str = "models/gemini-2.5-flash"
    slack_webhook_url: str = ""

    # Drift thresholds
    psi_threshold: float = 0.20
    ks_threshold: float = 0.15
    accuracy_drop_threshold: float = 0.05


settings = Settings()
