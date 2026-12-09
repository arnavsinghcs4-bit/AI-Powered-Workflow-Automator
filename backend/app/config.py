"""Application configuration."""

from pathlib import Path

from pydantic_settings import BaseSettings


def find_env_file() -> Path | None:
    """
    Find .env file by searching from current directory up to root.
    Checks: current dir, backend/, project root.
    """
    candidates = [
        Path(".env"),  # Current directory
        Path("backend") / ".env",  # If running from project root
        Path("..") / ".env",  # If running from backend/
        Path("../..") / ".env",  # Fallback
    ]

    for candidate in candidates:
        if candidate.exists():
            return candidate.resolve()

    return None


class Config(BaseSettings):
    """Application config loaded from environment."""

    # Database
    SUPABASE_DIRECT_URL: str = ""
    SUPABASE_POOLED_URL: str = ""
    ALEMBIC_DATABASE_URL: str = ""
    DATABASE_TEST_URL: str = ""

    # Redis
    REDIS_URL: str = "redis://redis:6379"

    # Auth
    JWT_SECRET: str = "your-secret-key-change-me-in-production"
    JWT_ACCESS_TOKEN_LIFETIME: int = 15  # minutes
    JWT_REFRESH_TOKEN_LIFETIME: int = 7  # days

    # Rate limiting
    RATE_LIMIT_LOGIN: int = 5  # per minute
    RATE_LIMIT_REGISTER: int = 3  # per minute
    ENABLE_RATE_LIMITING: bool = True

    # Environment
    ENV: str = "dev"

    # Token budget
    MAX_TOKENS_BUDGET: int = 100000  # ceiling: max tokens per run across all steps

    def __init__(self, **data):
        super().__init__(**data)

        # Validate SUPABASE_POOLED_URL is set
        if not self.SUPABASE_POOLED_URL:
            raise ValueError(
                "SUPABASE_POOLED_URL must be set in .env or environment. "
                "Copy .env.example to .env and add your Supabase connection string."
            )

        # If SUPABASE_DIRECT_URL is not set, use SUPABASE_POOLED_URL as fallback
        # (useful for testing with a single test database)
        if not self.SUPABASE_DIRECT_URL:
            self.SUPABASE_DIRECT_URL = self.SUPABASE_POOLED_URL

        # Validate JWT_SECRET on startup (skip in dev/test/ci)
        is_production = self.ENV not in ("dev", "test", "ci")
        if (
            is_production
            and self.JWT_SECRET == "your-secret-key-change-me-in-production"
        ):
            raise ValueError(
                "JWT_SECRET must be changed from the placeholder value in production. "
                "Set ENV=dev to allow the placeholder, or provide a real JWT_SECRET."
            )

        # Validate JWT_SECRET length in production only
        if is_production and len(self.JWT_SECRET) < 32:
            raise ValueError(
                "JWT_SECRET must be at least 32 characters long in production. "
                "Generate a secure key and set JWT_SECRET in your environment."
            )

    class Config:
        env_file = find_env_file()
        case_sensitive = True


# Load config once at module import
try:
    config = Config()
except ValueError as e:
    # Re-raise with context about where .env should be
    raise ValueError(
        f"Configuration Error: {e}\n\n"
        f"Setup: cp .env.example .env (in project root), then add your Supabase URLs."
    ) from e
