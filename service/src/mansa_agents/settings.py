from functools import lru_cache

import anthropic
from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configuration from environment variables (and .env on a developer machine)."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    office_shared_secret: SecretStr = SecretStr("")
    database_url: str = "sqlite+aiosqlite:///./mansa_agents.db"

    odoo_url: str = ""
    odoo_database: str = ""
    odoo_api_key: SecretStr = SecretStr("")

    google_service_account_file: str = ""
    purchasing_sheet_id: str = ""
    # The asset pipeline's "products" folder: products/<supplier>/<sku>/photos/.
    products_drive_folder_id: str = ""
    # A Google Workspace user Pablo acts as in Drive (domain-wide delegation), so the
    # photos he uploads are owned by that user. Not needed with a shared drive.
    google_drive_impersonate: str = ""

    # Reminders by email as well as in the office app. All optional: without a
    # host, reminders only appear in Pablo's chat.
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: SecretStr = SecretStr("")
    reminder_from: str = ""
    reminder_to: str = ""
    # Elizabeth's morning status: the hour in Panamá it is sent from, and who gets it
    # by email (comma separated; REMINDER_TO when empty).
    projects_status_hour: int = 7
    projects_email_to: str = ""
    # Where links in reminder emails point: the office app.
    office_url: str = "http://localhost:3000"

    anthropic_api_key: SecretStr = SecretStr("")
    claude_model: str = "claude-opus-5-5"

    def claude_client(self) -> anthropic.AsyncAnthropic:
        """Claude client using the API key from settings (``.env`` in development)."""
        key = self.anthropic_api_key.get_secret_value()
        if not key:
            raise RuntimeError("ANTHROPIC_API_KEY is not set in the service's environment or .env")
        return anthropic.AsyncAnthropic(api_key=key)


@lru_cache
def get_settings() -> Settings:
    return Settings()
