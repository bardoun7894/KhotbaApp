"""Admin handlers for managing Khatibs."""
from telegram import Update
from telegram.ext import ContextTypes, CallbackQueryHandler, MessageHandler, filters

from src.bot.keyboards import (
    get_khatib_menu_keyboard,
    get_khatib_management_keyboard,
    get_khatibs_list_keyboard,
    get_back_keyboard,
)
from src.models import AsyncSessionLocal
from src.services import KhatibService
from src.config import KHATIB_USER_IDS, SUPER_ADMIN_ID


async def manage_khatibs_menu(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Show Khatib management menu."""
    query = update.callback_query
    await query.answer()

    user_id = update.effective_user.id
    if user_id != SUPER_ADMIN_ID:
        await query.edit_message_text("⛔ غير مصرح لك بهذه العملية.")
        return

    await query.edit_message_text(
        "👥 إدارة الخطباء\n\n"
        "اختر العملية المطلوبة:",
        reply_markup=get_khatib_management_keyboard()
    )


async def list_khatibs(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """List all authorized Khatibs."""
    query = update.callback_query
    await query.answer()

    user_id = update.effective_user.id
    if user_id != SUPER_ADMIN_ID:
        await query.edit_message_text("⛔ غير مصرح لك بهذه العملية.")
        return

    async with AsyncSessionLocal() as session:
        service = KhatibService(session)
        khatibs = await service.get_all_khatibs()

        # Also include Khatibs from .env that might not be in DB
        env_khatibs_info = []
        for env_id in KHATIB_USER_IDS:
            exists_in_db = any(k.telegram_user_id == env_id for k in khatibs)
            if not exists_in_db:
                # Add placeholder for env Khatibs
                from src.models import AuthorizedKhatib
                placeholder = AuthorizedKhatib(
                    telegram_user_id=env_id,
                    name=f"خطيب #{env_id}",
                    username=None,
                    added_by=0
                )
                env_khatibs_info.append(placeholder)

        all_khatibs = env_khatibs_info + list(khatibs)

        if not all_khatibs:
            await query.edit_message_text(
                "📋 لا يوجد خطباء مسجلين حالياً.",
                reply_markup=get_back_keyboard("admin:manage_khatibs", "⬅️ رجوع")
            )
            return

        message = "📋 قائمة الخطباء المصرح لهم:\n\n"
        message += "اضغط على ❌ لإزالة خطيب:\n"
        message += "(الخطباء من الإعدادات 🔒 لا يمكن إزالتهم من هنا)\n"

        await query.edit_message_text(
            message,
            reply_markup=get_khatibs_list_keyboard(all_khatibs, KHATIB_USER_IDS)
        )


async def start_add_khatib(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Start the process of adding a new Khatib."""
    query = update.callback_query
    await query.answer()

    user_id = update.effective_user.id
    if user_id != SUPER_ADMIN_ID:
        await query.edit_message_text("⛔ غير مصرح لك بهذه العملية.")
        return

    context.user_data["awaiting_khatib_forward"] = True

    await query.edit_message_text(
        "➕ إضافة خطيب جديد\n\n"
        "الرجاء إعادة توجيه (Forward) أي رسالة من الخطيب المراد إضافته.\n\n"
        "أو أرسل معرف المستخدم (User ID) مباشرة.\n\n"
        "للإلغاء اضغط /cancel",
        reply_markup=get_back_keyboard("admin:manage_khatibs", "⬅️ إلغاء")
    )


async def handle_khatib_forward(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle forwarded message or user ID for adding new Khatib."""
    if not context.user_data.get("awaiting_khatib_forward"):
        return

    user_id = update.effective_user.id
    if user_id != SUPER_ADMIN_ID:
        return

    # Check if it's a forwarded message
    if update.message.forward_origin:
        from telegram import MessageOriginUser
        if isinstance(update.message.forward_origin, MessageOriginUser):
            new_khatib_id = update.message.forward_origin.sender_user.id
            new_khatib_name = update.message.forward_origin.sender_user.full_name
            new_khatib_username = update.message.forward_origin.sender_user.username
        else:
            await update.message.reply_text(
                "❌ لا يمكن الحصول على معلومات المستخدم.\n"
                "تأكد أن الخطيب لم يخفي حسابه.",
                reply_markup=get_back_keyboard("admin:manage_khatibs", "⬅️ رجوع")
            )
            return
    else:
        # Check if it's a user ID
        text = update.message.text.strip()
        if text.isdigit():
            new_khatib_id = int(text)
            new_khatib_name = f"خطيب #{new_khatib_id}"
            new_khatib_username = None
        else:
            await update.message.reply_text(
                "❌ الرجاء إعادة توجيه رسالة من الخطيب أو إرسال معرفه (رقم).",
            )
            return

    # Add to database
    async with AsyncSessionLocal() as session:
        service = KhatibService(session)

        # Check if already authorized
        if await service.is_khatib(new_khatib_id):
            await update.message.reply_text(
                f"✅ الخطيب {new_khatib_name} مصرح له بالفعل!",
                reply_markup=get_back_keyboard("admin:manage_khatibs", "⬅️ رجوع")
            )
            context.user_data["awaiting_khatib_forward"] = False
            return

        khatib = await service.add_khatib(
            telegram_user_id=new_khatib_id,
            name=new_khatib_name,
            username=new_khatib_username,
            added_by=user_id
        )

        context.user_data["awaiting_khatib_forward"] = False

        username_str = f"@{new_khatib_username}" if new_khatib_username else ""
        await update.message.reply_text(
            f"✅ تمت إضافة الخطيب بنجاح!\n\n"
            f"👤 الاسم: {new_khatib_name}\n"
            f"🆔 المعرف: {new_khatib_id}\n"
            f"{username_str}",
            reply_markup=get_back_keyboard("admin:manage_khatibs", "⬅️ رجوع للقائمة")
        )


async def remove_khatib(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Remove a Khatib from authorization."""
    query = update.callback_query
    await query.answer()

    user_id = update.effective_user.id
    if user_id != SUPER_ADMIN_ID:
        await query.edit_message_text("⛔ غير مصرح لك بهذه العملية.")
        return

    parts = query.data.split(":")
    khatib_id = int(parts[2])

    # Can't remove Khatibs from .env
    if khatib_id in KHATIB_USER_IDS:
        await query.edit_message_text(
            "⛔ لا يمكن إزالة هذا الخطيب لأنه مسجل في إعدادات النظام.",
            reply_markup=get_back_keyboard("admin:list_khatibs", "⬅️ رجوع")
        )
        return

    async with AsyncSessionLocal() as session:
        service = KhatibService(session)
        khatib = await service.get_khatib_by_id(khatib_id)

        if khatib:
            name = khatib.name
            await service.remove_khatib(khatib_id)
            await query.edit_message_text(
                f"✅ تمت إزالة الخطيب {name} بنجاح.",
                reply_markup=get_back_keyboard("admin:list_khatibs", "⬅️ رجوع")
            )
        else:
            await query.edit_message_text(
                "❌ الخطيب غير موجود.",
                reply_markup=get_back_keyboard("admin:list_khatibs", "⬅️ رجوع")
            )


async def cancel_add_khatib(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Cancel the add khatib process."""
    context.user_data["awaiting_khatib_forward"] = False
    await update.message.reply_text(
        "❌ تم الإلغاء.",
        reply_markup=get_back_keyboard("admin:manage_khatibs", "⬅️ رجوع للقائمة")
    )


# Callback handlers for admin (no conflict with text)
admin_callback_handlers = [
    CallbackQueryHandler(manage_khatibs_menu, pattern="^admin:manage_khatibs$"),
    CallbackQueryHandler(list_khatibs, pattern="^admin:list_khatibs$"),
    CallbackQueryHandler(start_add_khatib, pattern="^admin:add_khatib$"),
    CallbackQueryHandler(remove_khatib, pattern="^admin:remove_khatib:"),
]

# Message handler for adding khatib (separate to control priority)
admin_message_handler = MessageHandler(
    filters.FORWARDED | (filters.TEXT & ~filters.COMMAND),
    handle_khatib_forward
)

# Combined for backwards compatibility
admin_handlers = admin_callback_handlers + [admin_message_handler]
