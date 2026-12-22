from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "sqlite:///auction.db"
    secret_key: str
    access_token_minutes: int = 15        # short: it cannot be taken back
    refresh_token_days: int = 7           # long: kept in the database, can be taken back


settings = Settings()
