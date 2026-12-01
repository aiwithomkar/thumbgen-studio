import os
from dotenv import load_dotenv

load_dotenv()

OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
PIAPI_KEY = os.getenv("PIAPI_KEY")
USE_OPENROUTER = os.getenv("USE_OPENROUTER", "0").lower() in {"1", "true", "yes", "on"}

# Models
VISION_MODEL = "google/gemini-2.0-flash-lite-001"
TEXT_MODEL = "google/gemini-2.0-flash-lite-001"
IMAGE_MODEL = "nano-banana-pro"
HIGGSFIELD_IMAGE_MODEL = os.getenv("HIGGSFIELD_IMAGE_MODEL", "nano_banana_2")

# Paths
DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")
THUMBNAILS_DIR = os.path.join(DATA_DIR, "thumbnails")
GENERATED_DIR = os.path.join(DATA_DIR, "generated")
TRANSCRIPTS_DIR = os.path.join(DATA_DIR, "transcripts")

# Ensure dirs exist
for d in [DATA_DIR, THUMBNAILS_DIR, GENERATED_DIR, TRANSCRIPTS_DIR]:
    os.makedirs(d, exist_ok=True)
