import os
from pathlib import Path
from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field, field_validator


class Settings(BaseSettings):
    """
    Centralized configuration for Intelligence Hub.
    Auto-loads from .env file. Fails fast if critical config missing.
    """
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore"  # Ignore extra fields in .env that aren't defined here
    )
    
    # === App Metadata ===
    APP_NAME: str = Field(default="Intelligence Hub")
    DEBUG: bool = Field(default=False)
    VERSION: str = Field(default="0.1.0")
    
    # === API Keys (Critical) ===
    GROQ_API_KEY: str = Field(...)
    
    # === Paths ===
    BASE_DIR: Path = Field(default_factory=lambda: Path(__file__).resolve().parent.parent)
    UPLOAD_DIR: Path = Field(default=Path("./uploads"))
    REPORTS_DIR: Path = Field(default=Path("./reports"))
    TEMPLATES_DIR: Path = Field(default=Path("./templates"))
    
    # === File Handling ===
    MAX_FILE_SIZE_MB: int = Field(default=50)
    ALLOWED_EXTENSIONS: set[str] = Field(default={".csv", ".pdf", ".xlsx", ".json"})
    
    # === LLM Configuration ===
    GROQ_MODEL: str = Field(default="llama-3.3-70b-versatile")
    TEMPERATURE: float = Field(default=0.2)
    MAX_TOKENS: int = Field(default=4096)
    REQUEST_TIMEOUT: int = Field(default=60)
    
    # === Scheduler ===
    SCHEDULER_TIMEZONE: str = Field(default="Asia/Karachi")
    WEEKLY_REPORT_DAY: str = Field(default="mon")
    WEEKLY_REPORT_TIME: str = Field(default="09:00")
    
    @field_validator("GROQ_API_KEY")
    @classmethod
    def validate_groq_key(cls, v: str) -> str:
        """Fail fast if Groq key is missing or placeholder."""
        if not v or v == "your_groq_api_key_here":
            raise ValueError("GROQ_API_KEY is required. Get it from https://console.groq.com/keys")
        if not v.startswith("gsk_"):
            raise ValueError("GROQ_API_KEY should start with 'gsk_'. Check your key format.")
        return v
    
    @field_validator("UPLOAD_DIR", "REPORTS_DIR", "TEMPLATES_DIR")
    @classmethod
    def resolve_paths(cls, v: Path, info) -> Path:
        """Convert relative paths to absolute based on BASE_DIR."""
        if v.is_absolute():
            return v
        # Get BASE_DIR from the instance being validated
        base_dir = info.data.get("BASE_DIR", Path("."))
        return base_dir / v
    
    def ensure_directories(self) -> None:
        """Create upload and reports directories if they don't exist."""
        self.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
        self.REPORTS_DIR.mkdir(parents=True, exist_ok=True)
        self.TEMPLATES_DIR.mkdir(parents=True, exist_ok=True)


@lru_cache()
def get_settings() -> Settings:
    """
    Singleton pattern - loads settings once, caches for performance.
    Call this function everywhere you need config access.
    """
    settings = Settings()
    settings.ensure_directories()
    return settings


# Convenience export for direct import
settings = get_settings()


# === Quick Validation ===
if __name__ == "__main__":
    try:
        print(f"✅ Config loaded successfully")
        print(f"   App: {settings.APP_NAME} v{settings.VERSION}")
        print(f"   Upload dir: {settings.UPLOAD_DIR}")
        print(f"   Reports dir: {settings.REPORTS_DIR}")
        print(f"   Groq model: {settings.GROQ_MODEL}")
        print(f"   Timezone: {settings.SCHEDULER_TIMEZONE}")
        print(f"\n   Directories verified: {settings.UPLOAD_DIR.exists() and settings.REPORTS_DIR.exists()}")
    except Exception as e:
        print(f"❌ Config error: {e}")
        exit(1)