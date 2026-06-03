from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    # App settings
    APP_NAME: str = "Slip OCR Tax System"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = True

    # Database
    DATABASE_URL: str = "sqlite+aiosqlite:///./data/slips.db"

    # Anthropic API
    ANTHROPIC_API_KEY: str = ""
    CLAUDE_MODEL: str = "claude-sonnet-4-20250514"
    OCR_CONFIDENCE_THRESHOLD: float = 0.7

    # Ollama Configuration (Local AI Alternative)
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_VISION_MODEL: str = "qwen2-vl:7b"
    OLLAMA_LOGIC_MODEL: str = "qwen2.5:7b"
    USE_OLLAMA: bool = False

    # File paths
    INPUT_FOLDER: str = "./data/input"
    OUTPUT_FOLDER: str = "./data/output"
    MD_ARCHIVE_FOLDER: str = "./data/md_archive"

    # Image processing
    IMAGE_DPI: int = 300
    DESKEW_ENABLED: bool = True
    DENOISE_ENABLED: bool = True

    # Reconciliation
    DATE_TOLERANCE_DAYS: int = 3
    AMOUNT_TOLERANCE: float = 0.01
    VENDOR_MATCH_THRESHOLD: float = 0.8

    # Tax rates (Indonesia)
    PPN_RATE: float = 0.11
    PPH_21_BRACKETS: dict = {
        0: 0.05,
        60000000: 0.15,
        250000000: 0.25,
        500000000: 0.30,
        5000000000: 0.35
    }
    PPH_23_RATE: float = 0.02

    class Config:
        env_file = ".env"
        case_sensitive = False


settings = Settings()
