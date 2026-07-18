from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "enterprise-office-agent-api"
    database_url: str = "postgresql+psycopg://office_agent:office_agent@localhost:15432/office_agent"
    redis_url: str = "redis://localhost:16380/0"
    jwt_secret: str = "change-this-local-secret"
    llm_api_key: str = ""
    llm_model: str = "gpt-4.1-mini"
    embedding_model: str = "text-embedding-3-small"

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")


settings = Settings()
