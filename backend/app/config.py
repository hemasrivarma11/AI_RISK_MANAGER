from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[2] / ".env", extra="ignore"
    )
    app_name: str = "AI Risk Manager"
    app_env: str = "development"
    demo_mode: bool = False
    secret_key: str = ""
    database_url: str = "sqlite:///./ai_risk_manager.db"
    frontend_origin: str = "http://localhost:5173"
    access_token_expire_minutes: int = 480
    reports_dir: str = "./generated_reports"
    cookie_secure: bool = False


settings = Settings()
