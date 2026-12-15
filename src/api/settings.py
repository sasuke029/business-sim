"""Settings, read from environment variables (or a .env file). See .env.example."""
from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="BIZSIM_", extra="ignore")

    # storage and queue
    database_url: str = "postgresql+psycopg://bizsim:bizsim@localhost:5432/bizsim"
    redis_url: str = "redis://localhost:6379/0"
    queue_mode: str = Field("redis", pattern="^(redis|sync)$")   # sync: run jobs inside the API (tests, quick local use)
    queue_name: str = "bizsim"
    job_timeout_seconds: int = 1800

    # API
    cors_origins: list[str] = ["http://localhost:5173"]   # the Vite dev server; the built app needs none
    max_runs: int = 30
    max_weeks: int = 26

    # accounts and security
    secret_key: str = ""                  # required: signs CSRF tokens and encrypts two-factor secrets
    app_url: str = "http://localhost:8080"   # where the web app is, for links in emails
    cookie_secure: bool = True            # cookies only over HTTPS (browsers treat http://localhost as secure)
    session_idle_days: int = 7            # logged out after this long without using the app
    session_max_days: int = 30            # and after this long in any case
    password_min_length: int = 12
    check_breached_passwords: bool = True  # ask Have I Been Pwned (only 5 characters of a hash are sent)
    login_max_failures: int = 5           # failed logins for one email before a pause
    lockout_minutes: int = 15
    daily_simulations: int = 20           # per user per 24 hours (admins have no limit); admins can change it per user
    daily_impressions: int = 2

    # email
    mail_backend: str = Field("console", pattern="^(smtp|console|memory)$")   # console: print to the log
    smtp_host: str = "localhost"
    smtp_port: int = 1025
    smtp_user: str | None = None
    smtp_password: str | None = None
    smtp_starttls: bool = False
    smtp_ssl: bool = False
    mail_from: str = "business-sim <no-reply@business-sim.local>"

    # model data and configs (inside the image these are under /app)
    agents_path: str = "data/processed/agents.csv"
    cards_path: str = "data/processed/personas.jsonl"
    world_config: str = "config/world.yaml"
    engine_config: str = "config/engine.yaml"

    # language model for first impressions and quotes
    llm_provider: str = Field("ollama", pattern="^(ollama|anthropic)$")
    llm_model: str = "llama3.2:3b"
    ollama_host: str = "http://localhost:11434"
    llm_temperature: float = 0.9
    llm_timeout_seconds: int = 300


@lru_cache
def get_settings() -> Settings:
    return Settings()
