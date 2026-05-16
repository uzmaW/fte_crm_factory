"""
Central configuration management using pydantic-settings.
All settings are loaded from environment variables / .env file.
"""
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field
from functools import lru_cache


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # OpenAI
    openai_api_key: str = Field("sk-placeholder")
    openai_model: str = Field("gpt-4o")
    openai_embedding_model: str = Field("text-embedding-3-small")

    # Database
    database_url: str = Field(
        "postgresql://fte_user:fte_pass@localhost:5432/customer_success_fte"
    )
    database_pool_min: int = Field(5)
    database_pool_max: int = Field(20)

    # Kafka
    kafka_bootstrap_servers: str = Field("localhost:9092")
    kafka_topic_incoming: str = Field("fte.tickets.incoming")
    kafka_topic_escalations: str = Field("fte.escalations")
    kafka_topic_metrics: str = Field("fte.metrics")
    kafka_topic_dlq: str = Field("fte.dlq")
    kafka_consumer_group: str = Field("fte-message-processor")

    # Gmail
    gmail_credentials_file: str = Field("credentials/gmail_credentials.json")
    gmail_token_file: str = Field("credentials/gmail_token.json")
    gmail_poll_interval_seconds: int = Field(30)

    # Twilio / WhatsApp + SMS
    twilio_account_sid: str = Field("")
    twilio_auth_token: str = Field("")
    twilio_whatsapp_from: str = Field("whatsapp:+14155238886")
    twilio_phone_number: str = Field("")          # E.164 format e.g. +15005550006

    # Slack
    slack_bot_token: str = Field("")              # xoxb-...
    slack_signing_secret: str = Field("")         # from Slack app settings
    slack_app_id: str = Field("")

    # Microsoft Teams
    ms_teams_app_id: str = Field("")              # Azure AD App Registration client_id
    ms_teams_app_password: str = Field("")        # Azure AD App Registration client_secret

    # Application
    app_host: str = Field("0.0.0.0")
    app_port: int = Field(8000)
    app_debug: bool = Field(False)
    company_name: str = Field("TechCorp")
    support_email: str = Field("support@techcorp.io")
    log_level: str = Field("INFO")

    # Escalation
    escalation_slack_webhook: str = Field("")
    escalation_email: str = Field("")

    # reCAPTCHA v3
    recaptcha_site_key: str = Field("")
    recaptcha_secret_key: str = Field("")
    recaptcha_min_score: float = Field(0.5)

    # Google Workspace Admin
    google_workspace_domain: str = Field("")
    google_workspace_service_account_file: str = Field("credentials/workspace-sa.json")
    google_workspace_admin_email: str = Field("")
    app_base_url: str = Field("http://localhost:8000")

    # Admin auth
    admin_api_key: str = Field("")
    admin_jwt_secret: str = Field("")
    admin_jwt_expiry_minutes: int = Field(60)


@lru_cache()
def get_settings() -> Settings:
    return Settings()
