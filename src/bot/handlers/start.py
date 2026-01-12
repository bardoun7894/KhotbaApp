from telegram import Update
from telegram.ext import ContextTypes, CommandHandler

from src.bot.keyboards import get_khatib_menu_keyboard, get_language_keyboard
from src.models import AsyncSessionLocal
from src.services import KhatibService
from src.config import SUPER_ADMIN_ID


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /start command - route to appropriate interface based on user role."""
    user = update.effective_user
    user_id = user.id

    # Check if user is Khatib (from .env or database)
    async with AsyncSessionLocal() as session:
        service = KhatibService(session)
        user_is_khatib = await service.is_khatib(user_id)

    if user_is_khatib:
        # Check if super admin
        is_super = user_id == SUPER_ADMIN_ID
        # Khatib interface
        await update.message.reply_text(
            f"مرحباً {user.first_name}! 👋\n\n"
            "أنت مسجل كخطيب. يمكنك إضافة خطب جديدة وإدارة المحتوى.\n\n"
            "اختر من القائمة أدناه:",
            reply_markup=get_khatib_menu_keyboard(is_super_admin=is_super),
        )
    else:
        # Musalli interface
        await update.message.reply_text(
            "مرحباً بك في بوت خطب الجمعة! 🕌\n\n"
            "Welcome to the Friday Sermon Bot!\n\n"
            "اختر لغتك المفضلة / Choose your language:",
            reply_markup=get_language_keyboard(),
        )


start_handler = CommandHandler("start", start)
