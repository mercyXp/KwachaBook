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
    # Inbound merchant collections. "simulated" never calls a rail and labels every
    # receipt simulated. "http" accepts a signed Zamtel, MTN, or Airtel webhook
    # and records it as a real adapter receipt. It still does not call those APIs.
    collections_provider: str = "simulated"
    collections_webhook_secret: str = ""
    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    openai_chat_model: str = "gpt-4o-mini"
    openai_transcribe_model: str = "gpt-4o-mini-transcribe"

    @property
    def database_url_normalized(self) -> str:
        """Accept Render and Neon URLs and keep SSL query parameters.

        ``postgres://`` and ``postgresql://`` become ``postgresql+psycopg://``.
        ``sslmode=require`` and ``channel_binding=require`` stay on the URL so
        hosted Postgres still negotiates TLS.
        """
        url = self.database_url.strip()
        if url.startswith("postgres://"):
            url = "postgresql://" + url[len("postgres://") :]
        scheme, _, rest = url.partition("://")
        if scheme == "postgresql":
            url = "postgresql+psycopg://" + rest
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

    @property
    def collections_secret(self) -> str:
        secret = (self.collections_webhook_secret or "").strip()
        return secret or self.ussd_gateway_token

    @property
    def collections_are_simulated(self) -> bool:
        return self.collections_provider.strip().lower() != "http"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
