from fastapi import APIRouter, Depends, HTTPException, Request, Form
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import Optional
import os

from src.models import AsyncSessionLocal, Mosque
from src.web.dependencies import is_authenticated, templates

router = APIRouter(prefix="/mosques", tags=["mosques"])

async def get_db():
    async with AsyncSessionLocal() as session:
        yield session

@router.get("/", response_class=HTMLResponse)
async def list_mosques(request: Request):
    if not is_authenticated(request):
        return RedirectResponse(url="/login", status_code=302)
    
    async with AsyncSessionLocal() as session:
        result = await session.execute(select(Mosque).order_by(Mosque.created_at.desc()))
        mosques = result.scalars().all()
    
    return templates.TemplateResponse("mosques.html", {
        "request": request, 
        "mosques": mosques
    })

@router.post("/add")
async def add_mosque(
    request: Request,
    name: str = Form(...),
    code: str = Form(...),
    address: str = Form(None)
):
    if not is_authenticated(request):
        return RedirectResponse(url="/login", status_code=302)
        
    async with AsyncSessionLocal() as session:
        # Check if code exists
        existing = await session.execute(select(Mosque).where(Mosque.code == code))
        if existing.scalar_one_or_none():
            return RedirectResponse(url="/mosques?error=code_exists", status_code=302)
            
        mosque = Mosque(name=name, code=code, address=address)
        session.add(mosque)
        await session.commit()
        
    return RedirectResponse(url="/mosques?added=1", status_code=302)

@router.post("/{mosque_id}/delete")
async def delete_mosque(request: Request, mosque_id: int):
    if not is_authenticated(request):
        return RedirectResponse(url="/login", status_code=302)
        
    async with AsyncSessionLocal() as session:
        mosque = await session.get(Mosque, mosque_id)
        if mosque:
            await session.delete(mosque)
            await session.commit()
            
    return RedirectResponse(url="/mosques?deleted=1", status_code=302)
