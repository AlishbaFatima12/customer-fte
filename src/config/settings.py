"""Application settings using Pydantic BaseSettings.

All environment variables with defaults and validation.
"""

from functools import lru_cache
from typing import List, Optional

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ==========================================================================
    # Application
    # ==========================================================================
    app_name: str = Field(default="Customer Success Digital FTE")
    app_env: str = Field(default="development")
    app_debug: bool = Field(default=False)
    app_host: str = Field(default="0.0.0.0")
    app_port: int = Field(default=8000)

    # ==========================================================================
    # Database (PostgreSQL + pgvector)
    # ==========================================================================
    database_url: str = Field(
        default="postgresql://postgres:postgres@localhost:5432/customer_fte"
    )
    database_min_pool_size: int = Field(default=5)
    database_max_pool_size: int = Field(default=20)

    # ==========================================================================
    # Redis (Upstash Redis for async queue)
    # ==========================================================================
    redis_url: str = Field(default="redis://localhost:6379")

    # ==========================================================================
    # Kafka (supports Upstash Kafka with SASL authentication)
    # ==========================================================================
    kafka_bootstrap_servers: str = Field(default="localhost:9092")
    kafka_consumer_group: str = Field(default="customer-fte-workers")
    kafka_sasl_username: str = Field(default="")
    kafka_sasl_password: str = Field(default="")
    kafka_security_protocol: str = Field(default="PLAINTEXT")  # SASL_SSL for Upstash
    kafka_sasl_mechanism: str = Field(default="PLAIN")  # SCRAM-SHA-256 for Upstash

    # ==========================================================================
    # OpenAI
    # ==========================================================================
    openai_api_key: str = Field(default="")
    agent_model: str = Field(default="gpt-4o-mini")
    agent_max_tokens: int = Field(default=2000)
    agent_temperature: float = Field(default=0.7)

    # ==========================================================================
    # Gmail (SMTP with App Password)
    # ==========================================================================
    gmail_email: str = Field(default="")
    gmail_app_password: str = Field(default="")
    gmail_smtp_host: str = Field(default="smtp.gmail.com")
    gmail_smtp_port: int = Field(default=587)
    gmail_support_email: str = Field(default="support@cloudflow.example.com")
    support_email: str = Field(default="support@cloudflow.io")
    webhook_base_url: str = Field(default="http://localhost:8000")

    # ==========================================================================
    # Twilio (WhatsApp)
    # ==========================================================================
    twilio_account_sid: str = Field(default="")
    twilio_auth_token: str = Field(default="")
    twilio_whatsapp_number: str = Field(default="whatsapp:+14155238886")

    # ==========================================================================
    # API Configuration
    # ==========================================================================
    api_rate_limit_requests: int = Field(default=100)
    api_rate_limit_period: int = Field(default=60)
    cors_origins: str = Field(default="*")  # Allow all for local dev (file:// URLs)

    # ==========================================================================
    # Escalation
    # ==========================================================================
    escalation_email: str = Field(default="escalation@cloudflow.example.com")
    sentiment_escalation_threshold: float = Field(default=0.3)

    # ==========================================================================
    # Reporting
    # ==========================================================================
    report_timezone: str = Field(default="UTC")
    daily_report_hour: int = Field(default=0)

    # ==========================================================================
    # Computed Properties
    # ==========================================================================
    @property
    def cors_origins_list(self) -> List[str]:
        """Parse CORS origins from comma-separated string."""
        if self.cors_origins.strip() == "*":
            return ["*"]
        return [origin.strip() for origin in self.cors_origins.split(",")]

    @property
    def is_production(self) -> bool:
        """Check if running in production environment."""
        return self.app_env.lower() == "production"

    @property
    def is_development(self) -> bool:
        """Check if running in development environment."""
        return self.app_env.lower() == "development"

    # ==========================================================================
    # Validators
    # ==========================================================================
    @field_validator("agent_temperature")
    @classmethod
    def validate_temperature(cls, v: float) -> float:
        """Ensure temperature is between 0 and 2."""
        if not 0 <= v <= 2:
            raise ValueError("temperature must be between 0 and 2")
        return v

    @field_validator("sentiment_escalation_threshold")
    @classmethod
    def validate_sentiment_threshold(cls, v: float) -> float:
        """Ensure sentiment threshold is between 0 and 1."""
        if not 0 <= v <= 1:
            raise ValueError("sentiment_escalation_threshold must be between 0 and 1")
        return v

    @field_validator("daily_report_hour")
    @classmethod
    def validate_report_hour(cls, v: int) -> int:
        """Ensure report hour is valid (0-23)."""
        if not 0 <= v <= 23:
            raise ValueError("daily_report_hour must be between 0 and 23")
        return v


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()


# Global settings instance
settings = get_settings()
