from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "postgresql+psycopg://gridpulse:gridpulse_dev@localhost:5432/gridpulse"
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    smard_weeks_to_fetch: int = 26
    stock_days_to_fetch: int = 120
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


settings = Settings()
