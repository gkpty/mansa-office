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
