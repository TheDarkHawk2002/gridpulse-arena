from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "postgresql+psycopg://gridpulse:gridpulse_dev@localhost:5432/gridpulse"
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    smard_weeks_to_fetch: int = 26
    stock_days_to_fetch: int = 120

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
