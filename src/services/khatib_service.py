from typing import List, Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models import AuthorizedKhatib
from src.config import KHATIB_USER_IDS, SUPER_ADMIN_ID


class KhatibService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def is_khatib(self, user_id: int) -> bool:
        """Check if user is authorized as Khatib (from .env or database)."""
        # Check .env first (always valid)
        if user_id in KHATIB_USER_IDS:
            return True

        # Check database
        query = select(AuthorizedKhatib).where(
            AuthorizedKhatib.telegram_user_id == user_id,
            AuthorizedKhatib.is_active == True
        )
        result = await self.session.execute(query)
        return result.scalar_one_or_none() is not None

    async def is_super_admin(self, user_id: int) -> bool:
        """Check if user is the super admin."""
        return user_id == SUPER_ADMIN_ID

    async def get_all_khatibs(self) -> List[AuthorizedKhatib]:
        """Get all authorized Khatibs from database."""
        query = select(AuthorizedKhatib).where(
            AuthorizedKhatib.is_active == True
        ).order_by(AuthorizedKhatib.added_at.desc())
        result = await self.session.execute(query)
        return list(result.scalars().all())

    async def add_khatib(
        self,
        telegram_user_id: int,
        name: str,
        username: Optional[str],
        added_by: int
    ) -> AuthorizedKhatib:
        """Add a new authorized Khatib."""
        # Check if already exists
        existing = await self.get_khatib_by_id(telegram_user_id)
        if existing:
            # Reactivate if inactive
            if not existing.is_active:
                existing.is_active = True
                existing.name = name
                existing.username = username
                await self.session.commit()
            return existing

        khatib = AuthorizedKhatib(
            telegram_user_id=telegram_user_id,
            name=name,
            username=username,
            added_by=added_by
        )
        self.session.add(khatib)
        await self.session.commit()
        await self.session.refresh(khatib)
        return khatib

    async def remove_khatib(self, telegram_user_id: int) -> bool:
        """Remove (deactivate) a Khatib."""
        khatib = await self.get_khatib_by_id(telegram_user_id)
        if khatib:
            khatib.is_active = False
            await self.session.commit()
            return True
        return False

    async def get_khatib_by_id(self, telegram_user_id: int) -> Optional[AuthorizedKhatib]:
        """Get a Khatib by Telegram user ID."""
        query = select(AuthorizedKhatib).where(
            AuthorizedKhatib.telegram_user_id == telegram_user_id
        )
        result = await self.session.execute(query)
        return result.scalar_one_or_none()
