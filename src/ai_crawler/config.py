from dataclasses import dataclass, field
from pathlib import Path
import os

from dotenv import load_dotenv

# Project root: ai_crawler/
PROJECT_ROOT = Path(__file__).resolve().parents[2]

# Load environment variables
load_dotenv(PROJECT_ROOT / ".env")


@dataclass
class Settings:

    download_dir: Path = field(
        default_factory=lambda: PROJECT_ROOT / "downloaded_files"
    )

    browser_profile_dir: Path = field(
        default_factory=lambda: PROJECT_ROOT / "browser_profiles"
    )

    groq_api_key: str | None = None

    groq_model: str = "openai/gpt-oss-120b"

    groq_temperature: float = 0.3

    groq_max_tokens: int = 2048

    request_timeout: int = 60

    edge_debugging_port: int = 9222

    def __post_init__(self) -> None:

        self.download_dir = Path(self.download_dir)
        self.browser_profile_dir = Path(self.browser_profile_dir)

        self.groq_api_key = (
            self.groq_api_key or os.getenv("GROQ_API_KEY")
        )

        self.groq_model = os.getenv(
            "GROQ_MODEL",
            self.groq_model
        )

        self.groq_temperature = float(
            os.getenv("GROQ_TEMPERATURE", self.groq_temperature)
        )

        self.groq_max_tokens = int(
            os.getenv("GROQ_MAX_TOKENS", self.groq_max_tokens)
        )

        self.edge_debugging_port = int(
            os.getenv("EDGE_DEBUG_PORT", self.edge_debugging_port)
        )

        self.download_dir.mkdir(parents=True, exist_ok=True)
        self.browser_profile_dir.mkdir(parents=True, exist_ok=True)


settings = Settings()