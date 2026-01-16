"""Shared dependencies for web routes."""
import os
from typing import Optional

from fastapi import Request
from fastapi.templating import Jinja2Templates

# Get the directory of this file
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
templates = Jinja2Templates(directory=os.path.join(BASE_DIR, "templates"))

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
