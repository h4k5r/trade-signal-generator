import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

ALPHA_VANTAGE_API_KEY = os.getenv("ALPHA_VANTAGE_API_KEY")

if not ALPHA_VANTAGE_API_KEY:
    print("WARNING: ALPHA_VANTAGE_API_KEY is not set in the environment or .env file.")

def get_api_key() -> str | None:
    """Return the Alpha Vantage API key."""
    return ALPHA_VANTAGE_API_KEY
