"""FastAPI Web Dashboard for KhotbaApp."""
import os
from datetime import datetime
from typing import Optional

from fastapi import FastAPI, Request, Form, Depends, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy import select, func

from src.models import AsyncSessionLocal, Khutba, KhutbaStatus, AuthorizedKhatib
from src.services import KhatibService, KhutbaService
from src.config import SUPER_ADMIN_ID, KHATIB_USER_IDS

app = FastAPI(title="KhotbaApp Dashboard", docs_url=None, redoc_url=None)

# Get the directory of this file
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
templates = Jinja2Templates(directory=os.path.join(BASE_DIR, "templates"))

# Mount static files
app.mount("/static", StaticFiles(directory=os.path.join(BASE_DIR, "static")), name="static")


# Simple session-based auth (in production, use proper auth)
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "khotba2024")
sessions = {}


def get_session_id(request: Request) -> Optional[str]:
    """Get session ID from cookie."""
    return request.cookies.get("session_id")


def is_authenticated(request: Request) -> bool:
    """Check if user is authenticated."""
    session_id = get_session_id(request)
    return session_id in sessions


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
        result = await session.execute(
            select(Khutba).order_by(Khutba.created_at.desc()).limit(5)
        )
        recent_khutbas = result.scalars().all()

    return templates.TemplateResponse("dashboard.html", {
        "request": request,
        "khutba_count": khutba_count or 0,
        "published_count": published_count or 0,
        "khatib_count": khatib_count,
        "recent_khutbas": recent_khutbas,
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
        result = await session.execute(
            select(Khutba).order_by(Khutba.date.desc()).limit(50)
        )
        khutbas = result.scalars().all()

    return templates.TemplateResponse("khutbas.html", {
        "request": request,
        "khutbas": khutbas,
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
