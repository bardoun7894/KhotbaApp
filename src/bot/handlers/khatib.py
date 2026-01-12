from datetime import datetime, date

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ContextTypes,
    ConversationHandler,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    filters,
)

from src.bot.keyboards import (
    get_khatib_menu_keyboard,
    get_confirm_keyboard,
    get_confirm_publish_keyboard,
    get_publish_keyboard,
    get_drafts_keyboard,
    get_back_keyboard,
    get_calendar_keyboard,
    get_language_keyboard,
)
from src.models import AsyncSessionLocal
from src.services import KhutbaService, KhatibService
from src.config import SUPER_ADMIN_ID, KHATIB_USER_IDS

# Conversation states
WAITING_TITLE, WAITING_TEXT, CONFIRMING = range(3)


async def khatib_menu(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Show khatib main menu."""
    query = update.callback_query
    if query:
        await query.answer()
        user_id = update.effective_user.id
        is_super = user_id == SUPER_ADMIN_ID
        await query.edit_message_text(
            "اختر من القائمة أدناه:",
            reply_markup=get_khatib_menu_keyboard(is_super_admin=is_super),
        )
    return ConversationHandler.END


async def start_add_khutba(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Start the add khutba flow - show calendar."""
    query = update.callback_query
    await query.answer()

    today = datetime.now()
    await query.edit_message_text(
        "📅 اختر تاريخ الخطبة:",
        reply_markup=get_calendar_keyboard(today.year, today.month),
    )
    return ConversationHandler.END  # Calendar uses callbacks, not conversation


async def handle_calendar(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle calendar navigation and date selection."""
    query = update.callback_query
    await query.answer()

    data = query.data.split(":")
    action = data[1]

    if action == "ignore":
        return

    if action == "today":
        selected_date = datetime.now().date()
        context.user_data["khutba_date"] = selected_date
        await query.edit_message_text(
            f"✅ التاريخ: {selected_date.strftime('%Y-%m-%d')}\n\n"
            "📝 الآن أرسل عنوان الخطبة:"
        )
        context.user_data["waiting_for"] = "title"
        return

    if action == "day":
        year, month, day = int(data[2]), int(data[3]), int(data[4])
        selected_date = date(year, month, day)
        context.user_data["khutba_date"] = selected_date
        await query.edit_message_text(
            f"✅ التاريخ: {selected_date.strftime('%Y-%m-%d')}\n\n"
            "📝 الآن أرسل عنوان الخطبة:"
        )
        context.user_data["waiting_for"] = "title"
        return

    if action == "prev":
        year, month = int(data[2]), int(data[3])
        month -= 1
        if month < 1:
            month = 12
            year -= 1
        await query.edit_message_text(
            "📅 اختر تاريخ الخطبة:",
            reply_markup=get_calendar_keyboard(year, month),
        )
        return

    if action == "next":
        year, month = int(data[2]), int(data[3])
        month += 1
        if month > 12:
            month = 1
            year += 1
        await query.edit_message_text(
            "📅 اختر تاريخ الخطبة:",
            reply_markup=get_calendar_keyboard(year, month),
        )
        return


def get_done_keyboard() -> InlineKeyboardMarkup:
    """Keyboard to confirm text collection is done."""
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("✅ انتهيت - معاينة", callback_data="text:done")],
        [InlineKeyboardButton("❌ إلغاء", callback_data="khatib:menu")],
    ])


async def handle_text_input(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle text input for title and khutba text."""
    user_id = update.effective_user.id
    # Quick check from .env first
    if user_id not in KHATIB_USER_IDS:
        # Then check database
        async with AsyncSessionLocal() as session:
            service = KhatibService(session)
            if not await service.is_khatib(user_id):
                return

    waiting_for = context.user_data.get("waiting_for")

    if waiting_for == "title":
        title = update.message.text.strip()
        if len(title) < 3:
            await update.message.reply_text(
                "❌ العنوان قصير جداً. الرجاء إدخال عنوان أطول."
            )
            return

        context.user_data["khutba_title"] = title
        context.user_data["waiting_for"] = "text"
        context.user_data["khutba_text_parts"] = []  # Collect multiple messages
        await update.message.reply_text(
            f"✅ العنوان: {title}\n\n"
            "📖 الآن أرسل النص الكامل للخطبة.\n\n"
            "💡 إذا كان النص طويلاً، أرسله على عدة رسائل ثم اضغط 'انتهيت'",
            reply_markup=get_done_keyboard(),
        )
        return

    if waiting_for == "text":
        text = update.message.text.strip()
        # Collect text parts
        if "khutba_text_parts" not in context.user_data:
            context.user_data["khutba_text_parts"] = []
        context.user_data["khutba_text_parts"].append(text)

        total_chars = sum(len(p) for p in context.user_data["khutba_text_parts"])
        parts_count = len(context.user_data["khutba_text_parts"])

        # Edit existing status message or create new one
        status_msg_id = context.user_data.get("status_message_id")
        chat_id = update.message.chat_id

        new_text = (
            f"📥 تم استلام {parts_count} جزء ({total_chars} حرف)\n\n"
            "أرسل المزيد أو اضغط 'انتهيت' للمعاينة."
        )

        if status_msg_id:
            try:
                await context.bot.edit_message_text(
                    chat_id=chat_id,
                    message_id=status_msg_id,
                    text=new_text,
                    reply_markup=get_done_keyboard(),
                )
            except Exception:
                # If edit fails, send new message
                msg = await update.message.reply_text(new_text, reply_markup=get_done_keyboard())
                context.user_data["status_message_id"] = msg.message_id
        else:
            msg = await update.message.reply_text(new_text, reply_markup=get_done_keyboard())
            context.user_data["status_message_id"] = msg.message_id
        return


async def handle_text_done(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle when user finishes entering text."""
    query = update.callback_query
    await query.answer()

    text_parts = context.user_data.get("khutba_text_parts", [])
    if not text_parts:
        await query.edit_message_text(
            "❌ لم يتم إرسال أي نص. الرجاء إرسال نص الخطبة.",
            reply_markup=get_done_keyboard(),
        )
        return

    # Combine all text parts
    full_text = "\n\n".join(text_parts)
    context.user_data["khutba_text"] = full_text

    # Show preview
    khutba_date = context.user_data["khutba_date"]
    title = context.user_data["khutba_title"]
    text_preview = full_text[:300] + "..." if len(full_text) > 300 else full_text

    context.user_data["waiting_for"] = "confirm"
    await query.edit_message_text(
        "📋 معاينة الخطبة:\n"
        "━━━━━━━━━━━━━━━\n"
        f"📅 التاريخ: {khutba_date.strftime('%Y-%m-%d')}\n"
        f"📝 العنوان: {title}\n"
        f"📖 النص ({len(full_text)} حرف):\n{text_preview}\n"
        "━━━━━━━━━━━━━━━\n\n"
        "اختر الإجراء:",
        reply_markup=get_confirm_publish_keyboard(),
    )


async def confirm_khutba(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle confirmation and process the khutba."""
    query = update.callback_query
    await query.answer()

    action = query.data.split(":")[1]  # publish, draft, or no

    if action == "no":
        context.user_data.clear()
        await query.edit_message_text(
            "❌ تم إلغاء الإضافة.",
            reply_markup=get_back_keyboard("khatib:menu", "⬅️ العودة للقائمة"),
        )
        return

    publish_directly = (action == "publish")

    # Show processing message
    await query.edit_message_text(
        "⏳ جاري المعالجة...\n"
        "يتم الآن تلخيص الخطبة وترجمتها إلى اللغات المدعومة.\n"
        "الرجاء الانتظار..."
    )

    # Process with AI
    try:
        async with AsyncSessionLocal() as session:
            service = KhutbaService(session)
            khutba = await service.create_khutba(
                title_ar=context.user_data["khutba_title"],
                text_ar=context.user_data["khutba_text"],
                khutba_date=context.user_data["khutba_date"],
                khatib_id=update.effective_user.id,
                publish=publish_directly,
            )

            summary_preview = khutba.summary_ar[:500] if khutba.summary_ar else "لا يوجد ملخص"

            if publish_directly:
                await query.edit_message_text(
                    "✅ تمت المعالجة والنشر بنجاح!\n\n"
                    f"📝 الملخص:\n{summary_preview}\n\n"
                    "الآن يمكن للمصلين الاطلاع على الخطبة.",
                    reply_markup=get_back_keyboard("khatib:menu", "⬅️ العودة للقائمة"),
                )
            else:
                await query.edit_message_text(
                    "✅ تمت المعالجة وحفظ المسودة!\n\n"
                    f"📝 الملخص:\n{summary_preview}\n\n"
                    "يمكنك نشرها لاحقاً من قائمة المسودات.",
                    reply_markup=get_publish_keyboard(khutba.id),
                )

    except Exception as e:
        await query.edit_message_text(
            f"❌ حدث خطأ أثناء المعالجة:\n{str(e)}\n\n"
            "الرجاء المحاولة مرة أخرى.",
            reply_markup=get_back_keyboard("khatib:menu", "⬅️ العودة للقائمة"),
        )

    context.user_data.clear()


async def publish_khutba(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Publish a khutba."""
    query = update.callback_query
    await query.answer()

    khutba_id = int(query.data.split(":")[1])

    async with AsyncSessionLocal() as session:
        service = KhutbaService(session)
        khutba = await service.publish_khutba(khutba_id)

        if khutba:
            await query.edit_message_text(
                "✅ تم نشر الخطبة بنجاح!\n"
                "الآن يمكن للمصلين الاطلاع عليها.",
                reply_markup=get_back_keyboard("khatib:menu", "⬅️ العودة للقائمة"),
            )
        else:
            await query.edit_message_text(
                "❌ لم يتم العثور على الخطبة.",
                reply_markup=get_back_keyboard("khatib:menu", "⬅️ العودة للقائمة"),
            )


async def save_as_draft(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Save khutba as draft."""
    query = update.callback_query
    await query.answer()

    await query.edit_message_text(
        "✅ تم حفظ الخطبة كمسودة.\n"
        "يمكنك نشرها لاحقاً من قائمة المسودات.",
        reply_markup=get_back_keyboard("khatib:menu", "⬅️ العودة للقائمة"),
    )


async def show_drafts(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Show list of draft khutbas."""
    query = update.callback_query
    await query.answer()

    async with AsyncSessionLocal() as session:
        service = KhutbaService(session)
        drafts = await service.get_draft_khutbas(update.effective_user.id)

        if not drafts:
            await query.edit_message_text(
                "📋 لا توجد مسودات حالياً.",
                reply_markup=get_back_keyboard("khatib:menu", "⬅️ العودة للقائمة"),
            )
        else:
            await query.edit_message_text(
                "📋 المسودات المحفوظة:",
                reply_markup=get_drafts_keyboard(drafts),
            )


async def view_draft(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """View a specific draft khutba."""
    query = update.callback_query
    await query.answer()

    khutba_id = int(query.data.split(":")[1])

    async with AsyncSessionLocal() as session:
        service = KhutbaService(session)
        khutba = await service.get_khutba_with_translations(khutba_id)

        if khutba:
            text_preview = khutba.text_ar[:300] + "..." if len(khutba.text_ar) > 300 else khutba.text_ar

            await query.edit_message_text(
                f"📋 مسودة الخطبة:\n"
                f"━━━━━━━━━━━━━━━\n"
                f"📅 التاريخ: {khutba.date.strftime('%Y-%m-%d')}\n"
                f"📝 العنوان: {khutba.title_ar}\n"
                f"📖 الملخص: {khutba.summary_ar}\n\n"
                f"النص:\n{text_preview}",
                reply_markup=get_publish_keyboard(khutba.id),
            )
        else:
            await query.edit_message_text(
                "❌ لم يتم العثور على المسودة.",
                reply_markup=get_back_keyboard("khatib:menu", "⬅️ العودة للقائمة"),
            )


async def show_published(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Show list of published khutbas."""
    query = update.callback_query
    await query.answer()

    async with AsyncSessionLocal() as session:
        service = KhutbaService(session)
        khutbas = await service.get_published_khutbas()

        if not khutbas:
            await query.edit_message_text(
                "📚 لا توجد خطب منشورة حالياً.",
                reply_markup=get_back_keyboard("khatib:menu", "⬅️ العودة للقائمة"),
            )
        else:
            text = "📚 الخطب المنشورة:\n━━━━━━━━━━━━━━━\n"
            for k in khutbas[:10]:
                text += f"• {k.date.strftime('%Y-%m-%d')}: {k.title_ar[:40]}\n"

            await query.edit_message_text(
                text,
                reply_markup=get_back_keyboard("khatib:menu", "⬅️ العودة للقائمة"),
            )


async def preview_as_musalli(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Preview the bot as a musalli would see it."""
    query = update.callback_query
    await query.answer()

    # Create language keyboard with back button for khatib
    from src.config import SUPPORTED_LANGUAGES, LANGUAGE_NAMES
    buttons = []
    for lang_code in SUPPORTED_LANGUAGES:
        lang_name = LANGUAGE_NAMES.get(lang_code, lang_code)
        buttons.append(
            [InlineKeyboardButton(lang_name, callback_data=f"lang:{lang_code}")]
        )
    buttons.append([InlineKeyboardButton("⬅️ العودة للقائمة", callback_data="khatib:menu")])
    keyboard = InlineKeyboardMarkup(buttons)

    await query.edit_message_text(
        "👁️ عرض كمصلي\n"
        "━━━━━━━━━━━━━━━\n\n"
        "مرحباً بك في بوت خطب الجمعة! 🕌\n\n"
        "اختر لغتك المفضلة:",
        reply_markup=keyboard,
    )


# All khatib handlers (no conversation handler needed - using callbacks)
khatib_callback_handlers = [
    CallbackQueryHandler(khatib_menu, pattern="^khatib:menu$"),
    CallbackQueryHandler(start_add_khutba, pattern="^khatib:add$"),
    CallbackQueryHandler(handle_calendar, pattern="^cal:"),
    CallbackQueryHandler(handle_text_done, pattern="^text:done$"),
    CallbackQueryHandler(confirm_khutba, pattern="^confirm:"),
    CallbackQueryHandler(show_drafts, pattern="^khatib:drafts$"),
    CallbackQueryHandler(show_published, pattern="^khatib:published$"),
    CallbackQueryHandler(preview_as_musalli, pattern="^khatib:preview_musalli$"),
    CallbackQueryHandler(view_draft, pattern="^draft_view:"),
    CallbackQueryHandler(publish_khutba, pattern="^publish:"),
    CallbackQueryHandler(save_as_draft, pattern="^draft:"),
]

# Text handler for title and khutba text
khatib_text_handler = MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text_input)

# Keep for backwards compatibility (empty now)
khatib_conversation_handler = None
