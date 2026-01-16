from datetime import date, datetime
from hijri_converter import Gregorian

def format_date(date_obj: date) -> str:
    """Format date as YYYY-MM-DD (Hijri: YYYY-MM-DD)."""
    if isinstance(date_obj, datetime):
        date_obj = date_obj.date()
    
    g_str = date_obj.strftime("%Y-%m-%d")
    
    try:
        h_date = Gregorian(date_obj.year, date_obj.month, date_obj.day).to_hijri()
        h_str = f"{h_date.year:04d}-{h_date.month:02d}-{h_date.day:02d}"
        return f"{g_str} ({h_str})"
    except Exception:
        return g_str

def format_date_short(date_obj: date) -> str:
    """Format date as YYYY-MM-DD (Hijri Short)."""
    if isinstance(date_obj, datetime):
        date_obj = date_obj.date()
        
    g_str = date_obj.strftime("%Y-%m-%d")
    try:
        h_date = Gregorian(date_obj.year, date_obj.month, date_obj.day).to_hijri()
        return f"{g_str} ({h_date.day}/{h_date.month})"
    except:
        return g_str

def get_google_calendar_url(title: str, details: str, date_obj: date) -> str:
    """Generate Google Calendar link for a specific date."""
    if isinstance(date_obj, datetime):
        date_obj = date_obj.date()
        
    # Format: YYYYMMDD
    date_str = date_obj.strftime("%Y%m%d")
    
    # URL Encode params (simple replacement for spaces/newlines)
    title = title.replace(" ", "+")
    details = details.replace(" ", "+").replace("\n", "%0A")
    
    return f"https://www.google.com/calendar/render?action=TEMPLATE&text={title}&details={details}&dates={date_str}/{date_str}&ctz=Asia/Riyadh"
