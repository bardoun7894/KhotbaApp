import os
from dotenv import load_dotenv

load_dotenv()

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite+aiosqlite:///./khutba.db")

KHATIB_USER_IDS = [
    int(uid.strip())
    for uid in os.getenv("KHATIB_USER_IDS", "").split(",")
    if uid.strip()
]

# First Khatib in the list is the Super Admin (can manage other Khatibs)
SUPER_ADMIN_ID = KHATIB_USER_IDS[0] if KHATIB_USER_IDS else None

SUPPORTED_LANGUAGES = os.getenv("SUPPORTED_LANGUAGES", "ar,en,ur,tl,id,ml").split(",")

LANGUAGE_NAMES = {
    "ar": "العربية",
    "en": "English",
    "ur": "اردو",
    "tl": "Tagalog (Filipino)",
    "id": "Bahasa Indonesia",
    "ml": "Malayalam",
    "fr": "Français",
    "tr": "Türkçe",
    "ms": "Bahasa Melayu",
}
