from datetime import datetime, date
from typing import List

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes, CallbackQueryHandler
from sqlalchemy import select

from src.bot.keyboards import (
    get_language_keyboard,
    get_month_calendar_keyboard,
    get_view_type_keyboard,
    get_back_keyboard,
    get_pagination_keyboard,
    get_mosques_keyboard,
)
from src.bot.middleware import is_khatib
from src.models import AsyncSessionLocal, Mosque
from src.services import KhutbaService
from src.config import LANGUAGE_NAMES, SUPPORTED_LANGUAGES
from src.bot.utils import format_date, get_google_calendar_url


def get_language_keyboard_with_back() -> InlineKeyboardMarkup:
    """Create language selection keyboard with back to mosque selection."""
    buttons = []
    for lang_code in SUPPORTED_LANGUAGES:
        lang_name = LANGUAGE_NAMES.get(lang_code, lang_code)
        buttons.append(
            [InlineKeyboardButton(lang_name, callback_data=f"lang:{lang_code}")]
        )
    buttons.append([InlineKeyboardButton("⬅️ العودة للمساجد", callback_data="back:mosques")])
    return InlineKeyboardMarkup(buttons)


async def select_mosque(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle mosque selection."""
    query = update.callback_query
    await query.answer()

    mosque_id = int(query.data.split(":")[1])
    context.user_data["mosque_id"] = mosque_id
    
    # Get mosque name for display
    async with AsyncSessionLocal() as session:
        mosque = await session.get(Mosque, mosque_id)
        mosque_name = mosque.name if mosque else "Unknown"
    
    context.user_data["mosque_name"] = mosque_name

    await query.edit_message_text(
        f"🕌 المسجد: {mosque_name}\n\n"
        "اختر لغتك المفضلة / Choose your language:",
        reply_markup=get_language_keyboard_with_back(),
    )


async def select_language(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle language selection and show calendar."""
    query = update.callback_query
    await query.answer()

    lang_code = query.data.split(":")[1]
    context.user_data["language"] = lang_code

    lang_name = LANGUAGE_NAMES.get(lang_code, lang_code)
    mosque_id = context.user_data.get("mosque_id")
    mosque_name = context.user_data.get("mosque_name", "")

    async with AsyncSessionLocal() as session:
        service = KhutbaService(session)
        dates = await service.get_published_dates(mosque_id=mosque_id)

        today = date.today()
        
        # Show calendar
        if lang_code == "ar":
            message = f"🕌 {mosque_name}\n🌍 اللغة: {lang_name}\n\n📅 اختر تاريخ الخطبة:"
        else:
            message = f"🕌 {mosque_name}\n🌍 Language: {lang_name}\n\n📅 Select sermon date:"

        await query.edit_message_text(
            message,
            reply_markup=get_month_calendar_keyboard(
                today.year, today.month, lang_code, highlight_dates=dates
            ),
        )


async def handle_musalli_calendar(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle calendar interactions for Musalli."""
    query = update.callback_query
    await query.answer()

    data = query.data.split(":")
    action = data[1]
    mosque_id = context.user_data.get("mosque_id")
    
    # musalli_cal:nav:year:month:lang
    if action == "nav":
        year, month = int(data[2]), int(data[3])
        lang_code = data[4]
        
        async with AsyncSessionLocal() as session:
            service = KhutbaService(session)
            dates = await service.get_published_dates(mosque_id=mosque_id)
            
            await query.edit_message_reply_markup(
                reply_markup=get_month_calendar_keyboard(
                    year, month, lang_code, highlight_dates=dates
                )
            )
        return

    # musalli_cal:day:year:month:day:lang
    if action == "day":
        year, month, day = int(data[2]), int(data[3]), int(data[4])
        lang_code = data[5]
        selected_date = date(year, month, day)
        
        context.user_data["selected_date"] = selected_date
        
        # Trigger date selection logic
        await process_date_selection(update, context, selected_date, lang_code)
        return


async def process_date_selection(update: Update, context: ContextTypes.DEFAULT_TYPE, khutba_date: date, lang_code: str):
    """Process the selected date and show view options."""
    query = update.callback_query
    date_str = khutba_date.strftime("%Y-%m-%d")
    mosque_id = context.user_data.get("mosque_id")
    
    async with AsyncSessionLocal() as session:
        service = KhutbaService(session)
        khutba = await service.get_khutba_by_date(khutba_date, mosque_id=mosque_id)

        if khutba:
            # Prepare Google Calendar URL
            title_cal = khutba.title_ar
            details_cal = f"Khutba: {khutba.title_ar}\nSummary: {khutba.summary_ar or ''}"
            
            if lang_code == "ar":
                title = khutba.title_ar
                message = f"📅 {format_date(khutba_date)}\n📝 {title}\n\nاختر طريقة العرض:"
            else:
                # Get translation
                trans = next(
                    (t for t in khutba.translations if t.language_code == lang_code),
                    None,
                )
                if trans and trans.title_translated:
                    title = trans.title_translated
                    title_cal = title
                    details_cal = f"Khutba: {title}\nSummary: {trans.summary_translated or ''}"
                else:
                    title = khutba.title_ar
                message = f"📅 {format_date(khutba_date)}\n📝 {title}\n\nSelect view type:"

            google_url = get_google_calendar_url(title_cal, details_cal, khutba_date)
            
            await query.edit_message_text(
                message,
                reply_markup=get_view_type_keyboard(khutba.id, lang_code, google_cal_url=google_url),
            )
        else:
            if lang_code == "ar":
                message = "لم يتم العثور على خطبة لهذا التاريخ."
            else:
                message = "No sermon found for this date."

            # Go back to calendar (current month of selected date)
            async with AsyncSessionLocal() as session:
                service = KhutbaService(session)
                dates = await service.get_published_dates(mosque_id=mosque_id)
                
            await query.edit_message_text(
                message,
                reply_markup=get_month_calendar_keyboard(
                    khutba_date.year, khutba_date.month, lang_code, highlight_dates=dates
                ),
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

        date_str = format_date(khutba.date)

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
            # If standard back, we go to date view which is complex (needs ID). 
            # Or just back to Calendar?
            # Existing logic was back to "dates" list.
            # Now we should go back to View Type selection or Calendar?
            # Let's keep it simple: go back to calendar (today's month or selected date's month)
            # Actually, reusing get_back_keyboard with 'back:dates:lang' uses existing handler.
            # We should update back_handler to show calendar instead of dates list.
            back_text = "⬅️ رجوع" if lang_code == "ar" else "⬅️ Back"
            keyboard = get_back_keyboard(f"back:dates:{lang_code}", back_text)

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

    if destination == "mosques":
        # Go back to mosque selection
        async with AsyncSessionLocal() as session:
            result = await session.execute(select(Mosque).order_by(Mosque.name))
            mosques = result.scalars().all()
        
        await query.edit_message_text(
            "اختر المسجد / Select your mosque:",
            reply_markup=get_mosques_keyboard(mosques),
        )
    elif destination == "lang":
        await query.edit_message_text(
            "اختر لغتك المفضلة / Choose your language:",
            reply_markup=get_language_keyboard_with_back(),
        )
    elif destination == "dates":
        lang_code = parts[2] if len(parts) > 2 else context.user_data.get("language", "ar")
        lang_name = LANGUAGE_NAMES.get(lang_code, lang_code)
        mosque_id = context.user_data.get("mosque_id")
        mosque_name = context.user_data.get("mosque_name", "")
        
        # Show calendar instead of list
        async with AsyncSessionLocal() as session:
            service = KhutbaService(session)
            dates = await service.get_published_dates(mosque_id=mosque_id)
            
            # Use selected date or today to determining initial month
            selected_date = context.user_data.get("selected_date")
            if not selected_date:
                selected_date = date.today()
                
            if lang_code == "ar":
                message = f"🕌 {mosque_name}\n🌍 اللغة: {lang_name}\n\n📅 اختر تاريخ الخطبة:"
            else:
                message = f"🕌 {mosque_name}\n🌍 Language: {lang_name}\n\n📅 Select sermon date:"
            
            await query.edit_message_text(
                message,
                reply_markup=get_month_calendar_keyboard(
                    selected_date.year, selected_date.month, lang_code, highlight_dates=dates
                ),
            )


# List of musalli handlers
musalli_handlers = [
    CallbackQueryHandler(select_mosque, pattern="^mosque:"),
    CallbackQueryHandler(select_language, pattern="^lang:"),
    CallbackQueryHandler(handle_musalli_calendar, pattern="^musalli_cal:"),
    CallbackQueryHandler(view_content, pattern="^view:"),
    CallbackQueryHandler(handle_page, pattern="^page:"),
    CallbackQueryHandler(back_handler, pattern="^back:"),
]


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
