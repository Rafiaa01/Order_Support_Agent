from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    OPENAI_API_KEY: str

    CUSTOMER_API_KEY_HEADER: str = "X-API-Key"

    CORS_ORIGINS: str = "http://localhost:3000,http://localhost:5173"

    MODEL_NAME: str = "gpt-4o-mini"

    DATA_DIR: str = "data"
    TRANSCRIPT_DIR: str = "transcripts"

    MAX_HISTORY_MESSAGES: int = 20
    SESSION_TIMEOUT_MINUTES: int = 60

    MCP_SERVER_URL: str = "http://127.0.0.1:8001/mcp"

    LOG_LEVEL: str = "INFO"
    LOG_FILE: str = "logs/app.log"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origins(self) -> list[str]:
        return [
            origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()
        ]

    @property
    def data_path(self) -> Path:
        return Path(self.DATA_DIR)

    @property
    def transcript_path(self) -> Path:
        return Path(self.TRANSCRIPT_DIR)

    @property
    def log_path(self) -> Path:
        return Path(self.LOG_FILE)


settings = Settings()
