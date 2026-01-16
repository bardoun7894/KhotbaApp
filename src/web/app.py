"""FastAPI Web Dashboard for KhotbaApp."""
import os
from datetime import datetime, date
from typing import Optional

from fastapi import FastAPI, Request, Form, Depends, HTTPException, BackgroundTasks
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select, func

from src.models import AsyncSessionLocal, Khutba, KhutbaStatus, AuthorizedKhatib
from src.services import KhatibService, KhutbaService
from src.config import SUPER_ADMIN_ID, KHATIB_USER_IDS

# Import shared dependencies
from src.web.dependencies import templates, is_authenticated, get_session_id, sessions, ADMIN_PASSWORD
from hijri_converter import Gregorian

def hijri_date_filter(date_obj):
    """Format date with Hijri conversion."""
    if not date_obj:
        return ""
    try:
        d = date_obj
        if isinstance(d, datetime):
            d = d.date()
        
        h_date = Gregorian(d.year, d.month, d.day).to_hijri()
        return f"{d.strftime('%Y-%m-%d')} ({h_date.day}/{h_date.month}/{h_date.year} هـ)"
    except Exception:
        if hasattr(date_obj, 'strftime'):
            return date_obj.strftime('%Y-%m-%d')
        return str(date_obj)

templates.env.filters["hijri_date"] = hijri_date_filter

app = FastAPI(title="KhotbaApp Dashboard", docs_url=None, redoc_url=None)

# Import routes AFTER app is created
from src.web.routes import mosques, progress

app.include_router(mosques.router)
app.include_router(progress.router)

# Get the directory of this file
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Mount static files
app.mount("/static", StaticFiles(directory=os.path.join(BASE_DIR, "static")), name="static")


@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    """Dashboard home page."""
    if not is_authenticated(request):
        return RedirectResponse(url="/login", status_code=302)

    async with AsyncSessionLocal() as session:
        # Get stats
        khutba_count = await session.scalar(
            select(func.count(Khutba.id))
        )
        published_count = await session.scalar(
            select(func.count(Khutba.id)).where(Khutba.status == KhutbaStatus.PUBLISHED)
        )
        khatib_count = await session.scalar(
            select(func.count(AuthorizedKhatib.id)).where(AuthorizedKhatib.is_active == True)
        )
        # Add env khatibs
        khatib_count = (khatib_count or 0) + len(KHATIB_USER_IDS)

        # Recent khutbas
        from sqlalchemy.orm import selectinload
        result = await session.execute(
            select(Khutba)
            .options(selectinload(Khutba.translations), selectinload(Khutba.mosque))
            .order_by(Khutba.created_at.desc())
            .limit(5)
        )
        recent_khutbas = result.scalars().all()

        # Chart Data: Khutbas per month (last 6 months)
        from sqlalchemy import text
        chart_query = text("""
            SELECT 
                TO_CHAR(date, 'YYYY-MM') as month,
                COUNT(*) as count
            FROM khutbas
            WHERE date >= CURRENT_DATE - INTERVAL '6 months'
            GROUP BY month
            ORDER BY month ASC
        """)
        chart_result = await session.execute(chart_query)
        chart_data_rows = chart_result.fetchall()
        
        # Convert to dict for easy lookup
        data_map = {row[0]: row[1] for row in chart_data_rows}
        
        # Generate last 6 months list
        chart_labels = []
        chart_values = []
        today = date.today()
        for i in range(5, -1, -1):
            d = today.replace(day=1)
            # Handle month subtraction logic simply by going back month by month
            # Or simpler:
            m = today.month - i
            y = today.year
            if m <= 0:
                m += 12
                y -= 1
            label = f"{y}-{m:02d}"
            chart_labels.append(label)
            chart_values.append(data_map.get(label, 0))

    return templates.TemplateResponse("dashboard.html", {
        "request": request,
        "khutba_count": khutba_count or 0,
        "published_count": published_count or 0,
        "khatib_count": khatib_count,
        "recent_khutbas": recent_khutbas,
        "chart_labels": chart_labels,
        "chart_values": chart_values,
    })


@app.get("/login", response_class=HTMLResponse)
async def login_page(request: Request, error: str = None):
    """Login page."""
    if is_authenticated(request):
        return RedirectResponse(url="/", status_code=302)
    return templates.TemplateResponse("login.html", {
        "request": request,
        "error": error,
    })


@app.post("/login")
async def login(request: Request, password: str = Form(...)):
    """Handle login."""
    if password == ADMIN_PASSWORD:
        import secrets
        session_id = secrets.token_hex(32)
        sessions[session_id] = {"logged_in": True}
        response = RedirectResponse(url="/", status_code=302)
        response.set_cookie(key="session_id", value=session_id, httponly=True)
        return response
    return RedirectResponse(url="/login?error=1", status_code=302)


@app.get("/logout")
async def logout(request: Request):
    """Handle logout."""
    session_id = get_session_id(request)
    if session_id in sessions:
        del sessions[session_id]
    response = RedirectResponse(url="/login", status_code=302)
    response.delete_cookie("session_id")
    return response


@app.get("/khatibs", response_class=HTMLResponse)
async def khatibs_list(request: Request):
    """List all Khatibs."""
    if not is_authenticated(request):
        return RedirectResponse(url="/login", status_code=302)

    async with AsyncSessionLocal() as session:
        service = KhatibService(session)
        db_khatibs = await service.get_all_khatibs()

        # Combine env and db khatibs
        all_khatibs = []

        # Add env khatibs first
        for env_id in KHATIB_USER_IDS:
            is_super = env_id == SUPER_ADMIN_ID
            all_khatibs.append({
                "telegram_user_id": env_id,
                "name": f"خطيب #{env_id}" + (" (Super Admin)" if is_super else ""),
                "username": None,
                "from_env": True,
                "is_super": is_super,
                "added_at": None,
            })

        # Add db khatibs
        for khatib in db_khatibs:
            if khatib.telegram_user_id not in KHATIB_USER_IDS:
                all_khatibs.append({
                    "telegram_user_id": khatib.telegram_user_id,
                    "name": khatib.name,
                    "username": khatib.username,
                    "from_env": False,
                    "is_super": False,
                    "added_at": khatib.added_at,
                })

    return templates.TemplateResponse("khatibs.html", {
        "request": request,
        "khatibs": all_khatibs,
    })


@app.post("/khatibs/add")
async def add_khatib(
    request: Request,
    telegram_id: int = Form(...),
    name: str = Form(...),
    username: str = Form(None)
):
    """Add a new Khatib."""
    if not is_authenticated(request):
        return RedirectResponse(url="/login", status_code=302)

    async with AsyncSessionLocal() as session:
        service = KhatibService(session)
        await service.add_khatib(
            telegram_user_id=telegram_id,
            name=name,
            username=username,
            added_by=0  # Web admin
        )

    return RedirectResponse(url="/khatibs?added=1", status_code=302)


@app.post("/khatibs/remove/{telegram_id}")
async def remove_khatib(request: Request, telegram_id: int):
    """Remove a Khatib."""
    if not is_authenticated(request):
        return RedirectResponse(url="/login", status_code=302)

    if telegram_id in KHATIB_USER_IDS:
        return RedirectResponse(url="/khatibs?error=env", status_code=302)

    async with AsyncSessionLocal() as session:
        service = KhatibService(session)
        await service.remove_khatib(telegram_id)

    return RedirectResponse(url="/khatibs?removed=1", status_code=302)


@app.get("/khutbas", response_class=HTMLResponse)
async def khutbas_list(request: Request):
    """List all Khutbas."""
    if not is_authenticated(request):
        return RedirectResponse(url="/login", status_code=302)

    async with AsyncSessionLocal() as session:
        from sqlalchemy.orm import selectinload
        result = await session.execute(
            select(Khutba)
            .options(selectinload(Khutba.mosque))
            .order_by(Khutba.date.desc())
            .limit(50)
        )
        khutbas = result.scalars().all()

    return templates.TemplateResponse("khutbas.html", {
        "request": request,
        "khutbas": khutbas,
    })


async def background_create_khutba(job_id: str, title_ar: str, text_ar: str, khutba_date: date, khatib_id: int):
    """Background task to create khutba with AI."""
    async with AsyncSessionLocal() as session:
        service = KhutbaService(session)
        try:
            await service.create_khutba(
                title_ar=title_ar,
                text_ar=text_ar,
                khutba_date=khutba_date,
                khatib_id=khatib_id,
                publish=False,
                job_id=job_id
            )
        except Exception as e:
            print(f"Error in background task: {e}")
            # Error is already handled/logged in service via failing the job


@app.post("/khutbas/add")
async def add_khutba(
    request: Request,
    background_tasks: BackgroundTasks,
    title: str = Form(...),
    text: str = Form(...),
    date_str: str = Form(..., alias="date"),
):
    """Handle adding a new Khutba."""
    if not is_authenticated(request):
        return RedirectResponse(url="/login", status_code=302)

    import uuid
    job_id = str(uuid.uuid4())
    
    # Parse date
    try:
        khutba_date = datetime.strptime(date_str, "%Y-%m-%d").date()
    except ValueError:
        return RedirectResponse(url="/khutbas?error=invalid_date", status_code=302)

    # Use a specific Khatib ID (e.g., current user or super admin)
    # Since we have simplistic auth, we'll use SUPER_ADMIN_ID or 0
    khatib_id = SUPER_ADMIN_ID or 0  # 0 indicates Web Admin

    background_tasks.add_task(
        background_create_khutba,
        job_id=job_id,
        title_ar=title,
        text_ar=text,
        khutba_date=khutba_date,
        khatib_id=khatib_id
    )

    return RedirectResponse(url=f"/progress/{job_id}", status_code=302)


@app.get("/progress/{job_id}", response_class=HTMLResponse)
async def view_progress(request: Request, job_id: str):
    """View progress page."""
    if not is_authenticated(request):
        return RedirectResponse(url="/login", status_code=302)
        
    return templates.TemplateResponse("progress.html", {
        "request": request,
        "job_id": job_id
    })


@app.get("/khutbas/{khutba_id}", response_class=HTMLResponse)
async def view_khutba(request: Request, khutba_id: int):
    """View a specific Khutba."""
    if not is_authenticated(request):
        return RedirectResponse(url="/login", status_code=302)

    async with AsyncSessionLocal() as session:
        service = KhutbaService(session)
        khutba = await service.get_khutba_with_translations(khutba_id)

        if not khutba:
            raise HTTPException(status_code=404, detail="Khutba not found")

    return templates.TemplateResponse("khutba_detail.html", {
        "request": request,
        "khutba": khutba,
    })


@app.post("/khutbas/{khutba_id}/publish")
async def publish_khutba(request: Request, khutba_id: int):
    """Publish a Khutba."""
    if not is_authenticated(request):
        return RedirectResponse(url="/login", status_code=302)

    async with AsyncSessionLocal() as session:
        service = KhutbaService(session)
        await service.publish_khutba(khutba_id)

    return RedirectResponse(url=f"/khutbas/{khutba_id}?published=1", status_code=302)


@app.post("/khutbas/{khutba_id}/unpublish")
async def unpublish_khutba(request: Request, khutba_id: int):
    """Unpublish a Khutba (set to draft)."""
    if not is_authenticated(request):
        return RedirectResponse(url="/login", status_code=302)

    async with AsyncSessionLocal() as session:
        khutba = await session.get(Khutba, khutba_id)
        if khutba:
            khutba.status = KhutbaStatus.DRAFT
            khutba.published_at = None
            await session.commit()

    return RedirectResponse(url=f"/khutbas/{khutba_id}?unpublished=1", status_code=302)


@app.post("/khutbas/{khutba_id}/delete")
async def delete_khutba(request: Request, khutba_id: int):
    """Delete a Khutba."""
    if not is_authenticated(request):
        return RedirectResponse(url="/login", status_code=302)

    async with AsyncSessionLocal() as session:
        khutba = await session.get(Khutba, khutba_id)
        if khutba:
            await session.delete(khutba)
            await session.commit()

    return RedirectResponse(url="/khutbas?deleted=1", status_code=302)
