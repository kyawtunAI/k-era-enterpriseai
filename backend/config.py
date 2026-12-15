"""App settings.

Reads values from the `.env` file once, and gives the rest of the app one simple
`settings` object to use. This keeps the key, model names, and paths in a single place
instead of scattered everywhere.
"""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # ---- LLM: Groq (free, OpenAI-compatible) ----
    groq_api_key: str = ""
    groq_base_url: str = "https://api.groq.com/openai/v1"
    llm_model: str = "openai/gpt-oss-20b"

    # ---- Embeddings: local & free (runs on your machine) ----
    embedding_model: str = "all-MiniLM-L6-v2"

    # ---- Storage ----
    chroma_path: str = "./data/chroma"
    raw_files_path: str = "./data/raw"

    # ---- Database (PostgreSQL) ----
    database_url: str = ""

    # ---- Auth ----
    jwt_secret: str = "dev-secret-change-me"
    jwt_expire_minutes: int = 1440   # 24 hours

    # ---- Google Sign-In (real identity; no passwords) ----
    google_client_id: str = ""   # OAuth 2.0 Web client ID from Google Cloud Console

    # ---- Email (for sending invitations; Gmail SMTP works) ----
    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 587
    smtp_user: str = ""          # your Gmail address
    smtp_password: str = ""      # a Gmail "App Password" (not your normal password)
    smtp_from: str = ""          # optional; defaults to smtp_user
    # "" / "auto" = send only from a hosted production deploy (local and tests stay off).
    # "true" forces sending wherever SMTP is configured. "false" never opens SMTP.
    # Kept as a string so an empty value means "auto" rather than a boolean default.
    # Reserved test domains are never mailed; see backend.email_util.
    email_enabled: str = ""
    app_base_url: str = "http://localhost:8000"   # used to build accept/decline links

    # Load from .env; ignore any extra keys (e.g. Celery/Langfuse) we don't read here.
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


# Import this everywhere: `from backend.config import settings`
settings = Settings()
