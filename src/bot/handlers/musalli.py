from datetime import datetime
from typing import List

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes, CallbackQueryHandler

from src.bot.keyboards import (
    get_language_keyboard,
    get_dates_keyboard,
    get_view_type_keyboard,
    get_back_keyboard,
    get_pagination_keyboard,
)
from src.bot.middleware import is_khatib
from src.models import AsyncSessionLocal
from src.services import KhutbaService
from src.config import LANGUAGE_NAMES, SUPPORTED_LANGUAGES


def split_text_into_pages(text: str, max_length: int = 3500) -> List[str]:
    """Split text into pages at paragraph boundaries."""
    if not text or len(text) <= max_length:
        return [text] if text else [""]

    pages = []
    paragraphs = text.split('\n\n')
    current_page = ""

    for para in paragraphs:
        # If single paragraph is too long, split by sentences
        if len(para) > max_length:
            if current_page:
                pages.append(current_page.strip())
                current_page = ""
            # Split long paragraph by sentences
            sentences = para.replace('. ', '.|').replace('؟ ', '؟|').replace('! ', '!|').split('|')
            for sentence in sentences:
                if len(current_page) + len(sentence) + 1 > max_length:
                    if current_page:
                        pages.append(current_page.strip())
                    current_page = sentence
                else:
                    current_page += (" " if current_page else "") + sentence
        elif len(current_page) + len(para) + 2 > max_length:
            if current_page:
                pages.append(current_page.strip())
            current_page = para
        else:
            current_page += ("\n\n" if current_page else "") + para

    if current_page:
        pages.append(current_page.strip())

    return pages if pages else [""]


def get_language_keyboard_with_back() -> InlineKeyboardMarkup:
    """Create language selection keyboard with back to khatib menu."""
    buttons = []
    for lang_code in SUPPORTED_LANGUAGES:
        lang_name = LANGUAGE_NAMES.get(lang_code, lang_code)
        buttons.append(
            [InlineKeyboardButton(lang_name, callback_data=f"lang:{lang_code}")]
        )
    buttons.append([InlineKeyboardButton("⬅️ العودة للقائمة", callback_data="khatib:menu")])
    return InlineKeyboardMarkup(buttons)


async def select_language(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle language selection."""
    query = update.callback_query
    await query.answer()

    lang_code = query.data.split(":")[1]
    context.user_data["language"] = lang_code

    lang_name = LANGUAGE_NAMES.get(lang_code, lang_code)

    async with AsyncSessionLocal() as session:
        service = KhutbaService(session)
        dates = await service.get_published_dates()

        if not dates:
            if lang_code == "ar":
                message = "لا توجد خطب منشورة حالياً.\nالرجاء المحاولة لاحقاً."
            else:
                message = "No sermons available yet.\nPlease check back later."

            await query.edit_message_text(
                message,
                reply_markup=get_back_keyboard("back:lang", "⬅️ Back"),
            )
        else:
            if lang_code == "ar":
                message = f"🌍 اللغة: {lang_name}\n\n📅 اختر تاريخ الخطبة:"
            else:
                message = f"🌍 Language: {lang_name}\n\n📅 Select sermon date:"

            await query.edit_message_text(
                message,
                reply_markup=get_dates_keyboard(dates, lang_code),
            )


async def select_date(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle date selection."""
    query = update.callback_query
    await query.answer()

    parts = query.data.split(":")
    date_str = parts[1]
    lang_code = parts[2]

    khutba_date = datetime.strptime(date_str, "%Y-%m-%d").date()
    context.user_data["selected_date"] = khutba_date

    async with AsyncSessionLocal() as session:
        service = KhutbaService(session)
        khutba = await service.get_khutba_by_date(khutba_date)

        if khutba:
            if lang_code == "ar":
                title = khutba.title_ar
                message = f"📅 {date_str}\n📝 {title}\n\nاختر طريقة العرض:"
            else:
                # Get translation
                trans = next(
                    (t for t in khutba.translations if t.language_code == lang_code),
                    None,
                )
                if trans and trans.title_translated:
                    title = trans.title_translated
                else:
                    title = khutba.title_ar
                message = f"📅 {date_str}\n📝 {title}\n\nSelect view type:"

            await query.edit_message_text(
                message,
                reply_markup=get_view_type_keyboard(khutba.id, lang_code),
            )
        else:
            if lang_code == "ar":
                message = "لم يتم العثور على خطبة لهذا التاريخ."
            else:
                message = "No sermon found for this date."

            await query.edit_message_text(
                message,
                reply_markup=get_back_keyboard(f"back:dates:{lang_code}"),
            )


async def view_content(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle view type selection and display content."""
    query = update.callback_query
    await query.answer()

    parts = query.data.split(":")
    view_type = parts[1]  # summary or full
    khutba_id = int(parts[2])
    lang_code = parts[3]

    await show_content_page(query, khutba_id, lang_code, view_type, 0)


async def show_content_page(query, khutba_id: int, lang_code: str, view_type: str, page: int) -> None:
    """Display a specific page of khutba content."""
    async with AsyncSessionLocal() as session:
        service = KhutbaService(session)
        khutba = await service.get_khutba_with_translations(khutba_id)

        if not khutba:
            await query.edit_message_text(
                "Content not found.",
                reply_markup=get_back_keyboard(f"back:dates:{lang_code}"),
            )
            return

        date_str = khutba.date.strftime("%Y-%m-%d")

        if lang_code == "ar":
            title = khutba.title_ar
            if view_type == "summary":
                content = khutba.summary_ar
                header = "📝 ملخص الخطبة"
            else:
                content = khutba.text_ar
                header = "📖 النص الكامل"
        else:
            trans = next(
                (t for t in khutba.translations if t.language_code == lang_code),
                None,
            )
            if trans:
                title = trans.title_translated or khutba.title_ar
                if view_type == "summary":
                    content = trans.summary_translated
                    header = "📝 Summary"
                else:
                    content = trans.text_full_translated
                    header = "📖 Full Text"
            else:
                # Fallback to Arabic
                title = khutba.title_ar
                content = khutba.summary_ar if view_type == "summary" else khutba.text_ar
                header = "📝 Summary" if view_type == "summary" else "📖 Full Text"

        # Split content into pages
        pages = split_text_into_pages(content or "", max_length=3500)
        total_pages = len(pages)

        # Ensure page is within bounds
        page = max(0, min(page, total_pages - 1))
        current_content = pages[page] if pages else ""

        # Format the message with header (only on first page) or page indicator
        if page == 0:
            message = (
                f"🕌 {header}\n"
                f"━━━━━━━━━━━━━━━\n"
                f"📅 {date_str}\n"
                f"📝 {title}\n"
                f"━━━━━━━━━━━━━━━\n\n"
                f"{current_content}"
            )
        else:
            # Subsequent pages - simpler header
            message = (
                f"🕌 {header}\n"
                f"━━━━━━━━━━━━━━━\n\n"
                f"{current_content}"
            )

        # Use pagination keyboard if multiple pages, otherwise simple back button
        if total_pages > 1:
            keyboard = get_pagination_keyboard(khutba_id, lang_code, view_type, page, total_pages)
        else:
            back_text = "⬅️ رجوع" if lang_code == "ar" else "⬅️ Back"
            keyboard = get_back_keyboard(f"date:{date_str}:{lang_code}", back_text)

        await query.edit_message_text(message, reply_markup=keyboard)


async def handle_page(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle page navigation for paginated content."""
    query = update.callback_query
    await query.answer()

    parts = query.data.split(":")
    # page:khutba_id:lang_code:view_type:page_num
    khutba_id = int(parts[1])
    lang_code = parts[2]
    view_type = parts[3]
    page = int(parts[4])

    await show_content_page(query, khutba_id, lang_code, view_type, page)


async def back_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle back navigation."""
    query = update.callback_query
    await query.answer()

    parts = query.data.split(":")
    destination = parts[1]
    user_is_khatib = is_khatib(update.effective_user.id)

    if destination == "lang":
        keyboard = get_language_keyboard_with_back() if user_is_khatib else get_language_keyboard()
        await query.edit_message_text(
            "اختر لغتك المفضلة / Choose your language:",
            reply_markup=keyboard,
        )
    elif destination == "dates":
        lang_code = parts[2] if len(parts) > 2 else context.user_data.get("language", "ar")
        lang_name = LANGUAGE_NAMES.get(lang_code, lang_code)

        async with AsyncSessionLocal() as session:
            service = KhutbaService(session)
            dates = await service.get_published_dates()

            if lang_code == "ar":
                message = f"🌍 اللغة: {lang_name}\n\n📅 اختر تاريخ الخطبة:"
            else:
                message = f"🌍 Language: {lang_name}\n\n📅 Select sermon date:"

            await query.edit_message_text(
                message,
                reply_markup=get_dates_keyboard(dates, lang_code),
            )


# List of musalli handlers
musalli_handlers = [
    CallbackQueryHandler(select_language, pattern="^lang:"),
    CallbackQueryHandler(select_date, pattern="^date:"),
    CallbackQueryHandler(view_content, pattern="^view:"),
    CallbackQueryHandler(handle_page, pattern="^page:"),
    CallbackQueryHandler(back_handler, pattern="^back:"),
]
