import os
from pathlib import Path
from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url

BASE_DIR = Path(__file__).resolve().parent.parent.parent
ENV_PATH = os.path.join(BASE_DIR, ".env")


class Settings(BaseSettings):
    """Application settings loaded from environment variables with batch processing support"""

    SRC_DIR: str = str(Path(__file__).resolve().parent.parent)

    # API settings
    API_TITLE: str = str(os.getenv("API_TITLE", "Apprel Shopping Advisor API"))
    API_DESCRIPTION: str = str(os.getenv("API_DESCRIPTION", "API for Apprel Shopping Advisor"))
    API_VERSION: str = str(os.getenv("API_VERSION", "0.0.1"))
    API_PORT: int = int(os.getenv("API_PORT", "8080"))
    DEBUG: bool = os.getenv("DEBUG", "False").lower() == "true"

    # Firebase settings - should be set in environment, no defaults here
    FIREBASE_STORAGE_BUCKET: str = str(os.getenv("FIREBASE_STORAGE_BUCKET"))
    FIREBASE_DATABASE_URL: str = str(os.getenv("FIREBASE_DATABASE_URL"))
    FIREBASE_CREDENTIALS: str = str(os.getenv("FIREBASE_CREDENTIALS"))

    # Anthropic Settings - should be set in environment, no defaults here
    ANTHROPIC_API_KEY: str = str(os.getenv("ANTHROPIC_API_KEY"))
    ANTHROPIC_API_URL: str = str(os.getenv("ANTHROPIC_API_URL", "https://api.anthropic.com/v1"))
    ANTHROPIC_MAX_TOKENS: int = int(os.getenv("ANTHROPIC_MAX_TOKENS", "20000"))
    ANTHROPIC_MODEL: str = str(os.getenv("ANTHROPIC_MODEL", "claude-sonnet-5-5"))

    # PostgreSQL settings
    POSTGRES_DSN: str = str(
        os.getenv("POSTGRES_DSN", "postgresql+asyncpg://postgres:postgres@localhost:5432/kip_shopping_advisor"))
    POSTGRES_USERNAME: str = str(os.getenv("POSTGRES_USERNAME"))
    POSTGRES_PASSWORD: str = str(os.getenv("POSTGRES_PASSWORD"))
    POSTGRES_POOL_SIZE: int = int(os.getenv("POSTGRES_POOL_SIZE", "10"))
    POSTGRES_MAX_OVERFLOW: int = int(os.getenv("POSTGRES_MAX_OVERFLOW", "20"))
    VECTOR_STORE_ROTTEN_TIME_SECONDS: int = int(os.getenv("VECTOR_STORE_ROTTEN_TIME_SECONDS", "604800"))  # 7 days
    vector_store_blob_connection_string: SecretStr = SecretStr("")

    # Similarity Feature extractor
    FEATURE_EXTRACTOR_MODEL_NAME: str = str(os.getenv("FEATURE_EXTRACTOR_MODEL_NAME", "Marqo/marqo-fashionCLIP"))
    FEATURE_EXTRACTOR_SECONDARY_MODEL_NAME: str = str(
        os.getenv("FEATURE_EXTRACTOR_SECONDARY_MODEL_NAME", "Marqo/marqo-fashionSigLIP"))
    FEATURE_EXTRACTOR_DEVICE: str = "auto"
    SIMILARITY_SEARCH_TOP_K: int = int(os.getenv("SIMILARITY_SEARCH_TOP_K", "3"))

    # Chat settings
    CHAT_RESPONSE_TOP_K: int = int(os.getenv("CHAT_RESPONSE_TOP_K", "3"))
    DEFAULT_COUNTRY_CODE: str = str(os.getenv("DEFAULT_COUNTRY_CODE"))
    DEFAULT_CURRENCY: str = str(os.getenv("DEFAULT_CURRENCY"))
    DEFAULT_GENDER: str = str(os.getenv("DEFAULT_GENDER"))

    # Resource optimization settings
    MAX_CATCH_SIZE: int = int(os.getenv("MAX_CATCH_SIZE", "1000"))

    # Processing settings
    DEFAULT_PALETTE_SIZE: int = int(os.getenv("DEFAULT_PALETTE_SIZE", "5"))  # Number of colors in the palette

    model_config = SettingsConfigDict(
        env_file=ENV_PATH,  # Force absolute path
        env_file_encoding='utf-8',
        extra='ignore'  # Ignore extra vars in .env
    )

    @property
    def postgres_dsn_with_auth(self) -> str:
        username = self.POSTGRES_USERNAME.strip()
        password = self.POSTGRES_PASSWORD.strip()
        if not username or not password:
            raise ValueError(
                "POSTGRES_USERNAME and POSTGRES_PASSWORD must be set."
            )

        parsed = make_url(self.POSTGRES_DSN)
        return parsed.set(
            username=username,
            password=password,
        ).render_as_string(hide_password=False)


# Create global settings object
settings = Settings()
