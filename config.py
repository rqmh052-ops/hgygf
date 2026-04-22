import os
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
OWNER_ID = int(os.getenv("OWNER_ID", "0").strip() or "0")

DB_PATH = os.getenv("DB_PATH", "bot.db").strip()

# Moderation / warnings
WARN_LIMIT = int(os.getenv("WARN_LIMIT", "3"))
WARN_PUNISHMENT = os.getenv("WARN_PUNISHMENT", "mute_6h").strip().lower()
WARN_MUTE_SECONDS = int(os.getenv("WARN_MUTE_SECONDS", str(6 * 60 * 60)))

# Protection
ANTI_SPAM_ENABLED = os.getenv("ANTI_SPAM_ENABLED", "1").strip() == "1"
SPAM_WINDOW_SECONDS = int(os.getenv("SPAM_WINDOW_SECONDS", "6"))
SPAM_MAX_MESSAGES = int(os.getenv("SPAM_MAX_MESSAGES", "5"))

ANTI_LINKS_ENABLED = os.getenv("ANTI_LINKS_ENABLED", "1").strip() == "1"
ANTI_LONG_MESSAGES_ENABLED = os.getenv("ANTI_LONG_MESSAGES_ENABLED", "1").strip() == "1"
MAX_MESSAGE_LENGTH = int(os.getenv("MAX_MESSAGE_LENGTH", "500"))

# Call / alert system
CALL_TRIGGER = os.getenv("CALL_TRIGGER", "نداء").strip()
CALL_COOLDOWN_SECONDS = int(os.getenv("CALL_COOLDOWN_SECONDS", "60"))

# Scheduler
DEFAULT_SCHEDULE_INTERVAL_SECONDS = int(os.getenv("DEFAULT_SCHEDULE_INTERVAL_SECONDS", str(5 * 60 * 60)))
SCHEDULER_TICK_SECONDS = int(os.getenv("SCHEDULER_TICK_SECONDS", "20"))

# Output format
HTML_PARSE_MODE = "HTML"
