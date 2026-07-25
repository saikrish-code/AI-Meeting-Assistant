import os
from dotenv import load_dotenv
from app.utils.logger import setup_logger

# Resolve workspace directories
WORKSPACE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))

# Initialize dotenv
env_path = os.path.join(WORKSPACE_ROOT, ".env")
if os.path.exists(env_path):
    load_dotenv(env_path)
else:
    # Attempt to copy .env.example if .env does not exist to make it easier for user
    example_path = os.path.join(WORKSPACE_ROOT, ".env.example")
    if os.path.exists(example_path):
        try:
            import shutil
            shutil.copyfile(example_path, env_path)
            print(f".env file created from .env.example at {env_path}")
            load_dotenv(env_path)
        except Exception as e:
            print(f"Warning: Failed to copy .env.example to .env: {e}")
    else:
        # Just load environment anyway
        load_dotenv()

# Initialize Logger
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
logger = setup_logger("settings", LOG_LEVEL)

# API Keys
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
HF_TOKEN = os.getenv("HF_TOKEN", "")

# Directory configurations
MEETINGS_DIR = os.path.abspath(os.path.join(WORKSPACE_ROOT, os.getenv("SAVE_DIR", "meetings")))
MODELS_DIR = os.path.abspath(os.path.join(WORKSPACE_ROOT, "models"))
LOGS_DIR = os.path.abspath(os.path.join(WORKSPACE_ROOT, "logs"))

# Ensure vital folders exist
os.makedirs(MEETINGS_DIR, exist_ok=True)
os.makedirs(MODELS_DIR, exist_ok=True)
os.makedirs(LOGS_DIR, exist_ok=True)

# Speech recognition defaults
WHISPER_MODEL_SIZE = os.getenv("WHISPER_MODEL_SIZE", "base")
DIARIZATION_MODEL = os.getenv("DIARIZATION_MODEL", "pyannote/speaker-diarization-3.1")

# UI styling defaults
THEME = os.getenv("THEME", "dark")
ACCENT_COLOR = os.getenv("ACCENT_COLOR", "blue")

# Database path
DB_PATH = os.path.join(MEETINGS_DIR, "meetings.db")

logger.info("Configuration settings initialized.")
logger.debug("WORKSPACE_ROOT: %s", WORKSPACE_ROOT)
logger.debug("MEETINGS_DIR: %s", MEETINGS_DIR)
logger.debug("MODELS_DIR: %s", MODELS_DIR)
logger.debug("DB_PATH: %s", DB_PATH)
if not OPENAI_API_KEY:
    logger.warning("OPENAI_API_KEY is not set. Summarization and RAG chat features will fail back to offline mocks.")
if not HF_TOKEN:
    logger.warning("HF_TOKEN is not set. Speaker diarization will fall back to dynamic energy-based speaker classification.")
