from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://kwachabook:kwachabook@127.0.0.1:5432/kwachabook"
    jwt_secret: str = "dev-only-change-me-kwachabook-prototype"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 720
    demo_mode: bool = True
    ussd_gateway_token: str = "kwachabook-demo-gateway"
    ussd_session_timeout_seconds: int = 180
    ussd_service_code: str = "*384*65#"
    sms_sender_name: str = "KwachaBook"
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"
    sms_provider: str = "simulated"
    momo_provider: str = "simulated"
    zra_provider: str = "simulated"
    vsdc_provider: str = "simulated"
    vsdc_webhook_url: str = ""
    llm_provider: str = "auto"
    stt_provider: str = "auto"
    sms_webhook_url: str = ""
    momo_webhook_url: str = ""
    zra_webhook_url: str = ""
    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    openai_chat_model: str = "gpt-4o-mini"
    openai_transcribe_model: str = "gpt-4o-mini-transcribe"

    @property
    def database_url_normalized(self) -> str:
        url = self.database_url.strip()
        if url.startswith("postgres://"):
            return "postgresql+psycopg://" + url[len("postgres://") :]
        if url.startswith("postgresql://") and "+psycopg" not in url.split("://", 1)[0]:
            return "postgresql+psycopg://" + url[len("postgresql://") :]
        return url

    @property
    def cors_origin_list(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]

    @property
    def openai_key(self) -> str | None:
        key = (self.openai_api_key or "").strip()
        return key or None

    @property
    def llm_uses_openai(self) -> bool:
        return bool(self.openai_key) and self.llm_provider.lower() in {"auto", "openai"}

    @property
    def stt_uses_openai(self) -> bool:
        return bool(self.openai_key) and self.stt_provider.lower() in {"auto", "openai"}


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
