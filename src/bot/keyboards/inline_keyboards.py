import calendar
from datetime import date, datetime
from typing import List

from telegram import InlineKeyboardButton, InlineKeyboardMarkup

from src.config import SUPPORTED_LANGUAGES, LANGUAGE_NAMES
from src.models import Khutba

# Arabic month names
ARABIC_MONTHS = [
    "يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو",
    "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"
]

ARABIC_DAYS = ["ن", "ث", "ر", "خ", "ج", "س", "ح"]  # Sat to Fri


def get_calendar_keyboard(year: int = None, month: int = None) -> InlineKeyboardMarkup:
    """Create a simple date selection keyboard with recent Fridays."""
    from datetime import timedelta

    today = datetime.now().date()
    buttons = []

    # Today button
    buttons.append([
        InlineKeyboardButton(f"📅 اليوم ({today.strftime('%Y-%m-%d')})", callback_data="cal:today")
    ])

    # Find recent Fridays (last 4 Fridays)
    current = today
    # Go back to find the most recent Friday
    days_since_friday = (current.weekday() - 4) % 7
    if days_since_friday == 0 and current == today:
        last_friday = current
    else:
        last_friday = current - timedelta(days=days_since_friday)

    fridays = []
    for i in range(4):
        friday = last_friday - timedelta(weeks=i)
        if friday != today:  # Don't duplicate if today is Friday
            fridays.append(friday)

    for friday in fridays[:3]:  # Show last 3 Fridays
        date_str = friday.strftime('%Y-%m-%d')
        buttons.append([
            InlineKeyboardButton(f"🕌 الجمعة {date_str}", callback_data=f"cal:day:{friday.year}:{friday.month}:{friday.day}")
        ])

    # Cancel button
    buttons.append([
        InlineKeyboardButton("❌ إلغاء", callback_data="khatib:menu")
    ])

    return InlineKeyboardMarkup(buttons)


def get_language_keyboard() -> InlineKeyboardMarkup:
    """Create language selection keyboard."""
    buttons = []
    for lang_code in SUPPORTED_LANGUAGES:
        lang_name = LANGUAGE_NAMES.get(lang_code, lang_code)
        buttons.append(
            [InlineKeyboardButton(lang_name, callback_data=f"lang:{lang_code}")]
        )
    return InlineKeyboardMarkup(buttons)


def get_dates_keyboard(dates: List[date], lang_code: str) -> InlineKeyboardMarkup:
    """Create date selection keyboard."""
    buttons = []
    for d in dates[:10]:  # Limit to 10 most recent
        date_str = d.strftime("%Y-%m-%d")
        buttons.append(
            [InlineKeyboardButton(date_str, callback_data=f"date:{date_str}:{lang_code}")]
        )

    # Add back button
    back_text = "رجوع" if lang_code == "ar" else "Back"
    buttons.append([InlineKeyboardButton(f"⬅️ {back_text}", callback_data="back:lang")])

    return InlineKeyboardMarkup(buttons)


def get_mosques_keyboard(mosques: list) -> InlineKeyboardMarkup:
    """Create mosque selection keyboard for Musalli."""
    buttons = []
    
    for mosque in mosques:
        buttons.append([
            InlineKeyboardButton(
                f"🕌 {mosque.name}",
                callback_data=f"mosque:{mosque.id}"
            )
        ])
    
    if not mosques:
        buttons.append([
            InlineKeyboardButton("لا توجد مساجد مسجلة", callback_data="ignore")
        ])
    
    return InlineKeyboardMarkup(buttons)


from src.models import Khutba
from hijri_converter import Gregorian
from src.bot.utils import format_date_short

# ... (Previous constants)

def get_month_calendar_keyboard(
    year: int, 
    month: int, 
    lang_code: str = "ar",
    highlight_dates: List[date] = None
) -> InlineKeyboardMarkup:
    """Create a month view calendar keyboard."""
    if highlight_dates is None:
        highlight_dates = []
        
    # Hijri conversion for header
    h_date = Gregorian(year, month, 15).to_hijri() # Mid-month approx
    h_month_name = h_date.month_name(lang_code)
    g_month_name = calendar.month_name[month]
    
    header_text = f"{g_month_name} {year} / {h_month_name} {h_date.year}"
    
    buttons = []
    # Header
    buttons.append([InlineKeyboardButton(header_text, callback_data="ignore")])
    
    # Weekdays header
    weekdays_ar = ["ن", "ث", "ر", "خ", "ج", "س", "ح"]
    weekdays_en = ["Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"]
    days_header = weekdays_ar if lang_code == "ar" else weekdays_en
    buttons.append([InlineKeyboardButton(d, callback_data="ignore") for d in days_header])
    
    # Days grid
    cal = calendar.monthcalendar(year, month)
    for week in cal:
        row = []
        for day in week:
            if day == 0:
                row.append(InlineKeyboardButton(" ", callback_data="ignore"))
                continue
                
            d_obj = date(year, month, day)
            is_highlighted = d_obj in highlight_dates
            
            if is_highlighted:
                text = f"✅ {day}"
            else:
                text = str(day)
                
            row.append(
                InlineKeyboardButton(
                    text, 
                    callback_data=f"musalli_cal:day:{year}:{month}:{day}:{lang_code}"
                )
            )
        buttons.append(row)
        
    # Navigation
    nav_row = []
    
    # Prev Month
    prev_m = month - 1
    prev_y = year
    if prev_m < 1:
        prev_m = 12
        prev_y -= 1
    nav_row.append(InlineKeyboardButton("<<", callback_data=f"musalli_cal:nav:{prev_y}:{prev_m}:{lang_code}"))
    
    # Next Month
    next_m = month + 1
    next_y = year
    if next_m > 12:
        next_m = 1
        next_y += 1
    nav_row.append(InlineKeyboardButton(">>", callback_data=f"musalli_cal:nav:{next_y}:{next_m}:{lang_code}"))
    
    buttons.append(nav_row)
    
    # Back button
    back_text = "⬅️ رجوع" if lang_code == "ar" else "⬅️ Back"
    buttons.append([InlineKeyboardButton(back_text, callback_data="back:lang")])
    
    return InlineKeyboardMarkup(buttons)

def get_view_type_keyboard(
    khutba_id: int, 
    lang_code: str,
    google_cal_url: str = None
) -> InlineKeyboardMarkup:
    """Create view type selection keyboard (summary/full text)."""
    if lang_code == "ar":
        summary_text = "📝 ملخص سريع"
        full_text = "📖 النص الكامل"
        back_text = "⬅️ رجوع"
        cal_text = "📅 إضافة للتقويم"
    else:
        summary_text = "📝 Quick Summary"
        full_text = "📖 Full Text"
        back_text = "⬅️ Back"
        cal_text = "📅 Add to Calendar"

    buttons = [
        [InlineKeyboardButton(summary_text, callback_data=f"view:summary:{khutba_id}:{lang_code}")],
        [InlineKeyboardButton(full_text, callback_data=f"view:full:{khutba_id}:{lang_code}")],
    ]
    
    if google_cal_url:
        buttons.append([InlineKeyboardButton(cal_text, url=google_cal_url)])
        
    buttons.append([InlineKeyboardButton(back_text, callback_data=f"back:dates:{lang_code}")])
    return InlineKeyboardMarkup(buttons)


def get_khatib_menu_keyboard(is_super_admin: bool = False) -> InlineKeyboardMarkup:
    """Create main menu keyboard for khatib."""
    buttons = [
        [InlineKeyboardButton("➕ إضافة خطبة جديدة", callback_data="khatib:add")],
        [InlineKeyboardButton("📋 المسودات", callback_data="khatib:drafts")],
        [InlineKeyboardButton("📚 الخطب المنشورة", callback_data="khatib:published")],
        [InlineKeyboardButton("👁️ عرض كمصلي", callback_data="khatib:preview_musalli")],
    ]
    # Super admin can manage other Khatibs
    if is_super_admin:
        buttons.append([InlineKeyboardButton("👥 إدارة الخطباء", callback_data="admin:manage_khatibs")])
    return InlineKeyboardMarkup(buttons)


def get_khatib_management_keyboard() -> InlineKeyboardMarkup:
    """Create keyboard for Khatib management."""
    buttons = [
        [InlineKeyboardButton("➕ إضافة خطيب جديد", callback_data="admin:add_khatib")],
        [InlineKeyboardButton("📋 قائمة الخطباء", callback_data="admin:list_khatibs")],
        [InlineKeyboardButton("⬅️ رجوع للقائمة", callback_data="khatib:menu")],
    ]
    return InlineKeyboardMarkup(buttons)


def get_khatibs_list_keyboard(khatibs: list, env_khatib_ids: list) -> InlineKeyboardMarkup:
    """Create keyboard listing all Khatibs with remove option."""
    buttons = []
    for khatib in khatibs:
        # Can't remove Khatibs from .env
        if khatib.telegram_user_id in env_khatib_ids:
            buttons.append([InlineKeyboardButton(
                f"🔒 {khatib.name} (من الإعدادات)",
                callback_data="ignore"
            )])
        else:
            buttons.append([InlineKeyboardButton(
                f"❌ {khatib.name}",
                callback_data=f"admin:remove_khatib:{khatib.telegram_user_id}"
            )])

    buttons.append([InlineKeyboardButton("⬅️ رجوع", callback_data="admin:manage_khatibs")])
    return InlineKeyboardMarkup(buttons)


def get_confirm_keyboard() -> InlineKeyboardMarkup:
    """Create confirmation keyboard for khutba preview."""
    buttons = [
        [
            InlineKeyboardButton("✅ تأكيد", callback_data="confirm:yes"),
            InlineKeyboardButton("❌ إلغاء", callback_data="confirm:no"),
        ]
    ]
    return InlineKeyboardMarkup(buttons)


def get_publish_keyboard(khutba_id: int) -> InlineKeyboardMarkup:
    """Create publish/draft keyboard after processing."""
    buttons = [
        [InlineKeyboardButton("🚀 نشر الآن", callback_data=f"publish:{khutba_id}")],
        [InlineKeyboardButton("📝 حفظ كمسودة", callback_data=f"draft:{khutba_id}")],
        [InlineKeyboardButton("⬅️ القائمة", callback_data="khatib:menu")],
    ]
    return InlineKeyboardMarkup(buttons)


def get_confirm_publish_keyboard() -> InlineKeyboardMarkup:
    """Create confirmation keyboard with direct publish option."""
    buttons = [
        [InlineKeyboardButton("🚀 تأكيد ونشر مباشرة", callback_data="confirm:publish")],
        [InlineKeyboardButton("📝 تأكيد وحفظ كمسودة", callback_data="confirm:draft")],
        [InlineKeyboardButton("❌ إلغاء", callback_data="confirm:no")],
    ]
    return InlineKeyboardMarkup(buttons)


def get_drafts_keyboard(drafts: List[Khutba]) -> InlineKeyboardMarkup:
    """Create keyboard for listing draft khutbas."""
    buttons = []
    for khutba in drafts[:10]:
        date_str = khutba.date.strftime("%Y-%m-%d")
        title_short = khutba.title_ar[:30] + "..." if len(khutba.title_ar) > 30 else khutba.title_ar
        buttons.append(
            [InlineKeyboardButton(
                f"📝 {date_str}: {title_short}",
                callback_data=f"draft_view:{khutba.id}"
            )]
        )

    buttons.append([InlineKeyboardButton("⬅️ رجوع للقائمة", callback_data="khatib:menu")])
    return InlineKeyboardMarkup(buttons)


def get_back_keyboard(callback_data: str, text: str = "⬅️ رجوع") -> InlineKeyboardMarkup:
    """Create simple back button keyboard."""
    return InlineKeyboardMarkup([[InlineKeyboardButton(text, callback_data=callback_data)]])


def get_pagination_keyboard(
    khutba_id: int,
    lang_code: str,
    view_type: str,
    current_page: int,
    total_pages: int
) -> InlineKeyboardMarkup:
    """Create pagination keyboard with Next/Prev buttons."""
    buttons = []
    nav_row = []

    # Previous button
    if current_page > 0:
        prev_text = "⬅️ السابق" if lang_code == "ar" else "⬅️ Prev"
        nav_row.append(InlineKeyboardButton(
            prev_text,
            callback_data=f"page:{khutba_id}:{lang_code}:{view_type}:{current_page - 1}"
        ))

    # Page indicator
    nav_row.append(InlineKeyboardButton(
        f"{current_page + 1}/{total_pages}",
        callback_data="ignore"
    ))

    # Next button
    if current_page < total_pages - 1:
        next_text = "التالي ➡️" if lang_code == "ar" else "Next ➡️"
        nav_row.append(InlineKeyboardButton(
            next_text,
            callback_data=f"page:{khutba_id}:{lang_code}:{view_type}:{current_page + 1}"
        ))

    buttons.append(nav_row)

    # Back button
    back_text = "⬅️ رجوع" if lang_code == "ar" else "⬅️ Back"
    buttons.append([InlineKeyboardButton(back_text, callback_data=f"back:dates:{lang_code}")])

    return InlineKeyboardMarkup(buttons)
