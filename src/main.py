import asyncio
import logging

from telegram.ext import Application

from src.config import TELEGRAM_BOT_TOKEN
from src.models import init_db
from src.bot.handlers import (
    start_handler,
    khatib_callback_handlers,
    khatib_text_handler,
    musalli_handlers,
    admin_callback_handlers,
    admin_message_handler,
)

# Configure logging
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)


async def post_init(application: Application) -> None:
    """Initialize database after application setup."""
    await init_db()
    logger.info("Database initialized")


def main() -> None:
    """Start the bot."""
    if not TELEGRAM_BOT_TOKEN:
        logger.error("TELEGRAM_BOT_TOKEN not set!")
        return

    # Create application
    application = (
        Application.builder()
        .token(TELEGRAM_BOT_TOKEN)
        .post_init(post_init)
        .build()
    )

    # Add handlers
    application.add_handler(start_handler)

    # Add khatib callback handlers (group 0 - default)
    for handler in khatib_callback_handlers:
        application.add_handler(handler)

    # Add admin callback handlers (group 0 - default, no conflict with text)
    for handler in admin_callback_handlers:
        application.add_handler(handler)

    # Add khatib text handler FIRST (group 0) - for title and text input
    # This gets priority over admin message handler
    application.add_handler(khatib_text_handler, group=0)

    # Add admin message handler (group 1) - for adding khatib via forward
    # This only runs if khatib_text_handler didn't handle the message
    application.add_handler(admin_message_handler, group=1)

    # Add musalli handlers
    for handler in musalli_handlers:
        application.add_handler(handler)

    # Start polling
    logger.info("Starting bot...")
    application.run_polling()


if __name__ == "__main__":
    main()
