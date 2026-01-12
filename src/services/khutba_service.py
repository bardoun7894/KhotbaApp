from datetime import date, datetime
from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.models import Khutba, KhutbaTranslation, KhutbaStatus
from src.config import SUPPORTED_LANGUAGES
from .ai_service import AIService


class KhutbaService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.ai_service = AIService()

    async def create_khutba(
        self,
        title_ar: str,
        text_ar: str,
        khutba_date: date,
        khatib_id: int,
        publish: bool = False,
    ) -> Khutba:
        """Create a new khutba with AI-generated summary and translations."""
        # Process with AI
        ai_result = await self.ai_service.process_khutba(
            title_ar=title_ar,
            text_ar=text_ar,
            target_languages=SUPPORTED_LANGUAGES,
        )

        # Create khutba
        khutba = Khutba(
            date=khutba_date,
            title_ar=title_ar,
            text_ar=text_ar,
            summary_ar=ai_result.get("summary_ar", ""),
            status=KhutbaStatus.PUBLISHED if publish else KhutbaStatus.DRAFT,
            created_by_khatib_id=khatib_id,
            published_at=datetime.utcnow() if publish else None,
        )
        self.session.add(khutba)
        await self.session.flush()

        # Create translations
        translations_data = ai_result.get("translations", {})
        for lang_code, trans_data in translations_data.items():
            translation = KhutbaTranslation(
                khutba_id=khutba.id,
                language_code=lang_code,
                title_translated=trans_data.get("title"),
                text_full_translated=trans_data.get("full_text", ""),
                summary_translated=trans_data.get("summary", ""),
            )
            self.session.add(translation)

        await self.session.commit()
        return khutba

    async def publish_khutba(self, khutba_id: int) -> Optional[Khutba]:
        """Publish a draft khutba."""
        result = await self.session.execute(
            select(Khutba).where(Khutba.id == khutba_id)
        )
        khutba = result.scalar_one_or_none()
        if khutba:
            khutba.status = KhutbaStatus.PUBLISHED
            khutba.published_at = datetime.utcnow()
            await self.session.commit()
        return khutba

    async def get_published_khutbas(self) -> List[Khutba]:
        """Get all published khutbas ordered by date descending."""
        result = await self.session.execute(
            select(Khutba)
            .where(Khutba.status == KhutbaStatus.PUBLISHED)
            .order_by(Khutba.date.desc())
        )
        return list(result.scalars().all())

    async def get_draft_khutbas(self, khatib_id: int) -> List[Khutba]:
        """Get all draft khutbas for a specific khatib."""
        result = await self.session.execute(
            select(Khutba)
            .where(
                Khutba.status == KhutbaStatus.DRAFT,
                Khutba.created_by_khatib_id == khatib_id,
            )
            .order_by(Khutba.date.desc())
        )
        return list(result.scalars().all())

    async def get_khutba_with_translations(self, khutba_id: int) -> Optional[Khutba]:
        """Get a khutba with all its translations."""
        result = await self.session.execute(
            select(Khutba)
            .options(selectinload(Khutba.translations))
            .where(Khutba.id == khutba_id)
        )
        return result.scalar_one_or_none()

    async def get_translation(
        self, khutba_id: int, language_code: str
    ) -> Optional[KhutbaTranslation]:
        """Get a specific translation for a khutba."""
        result = await self.session.execute(
            select(KhutbaTranslation).where(
                KhutbaTranslation.khutba_id == khutba_id,
                KhutbaTranslation.language_code == language_code,
            )
        )
        return result.scalar_one_or_none()

    async def get_published_dates(self) -> List[date]:
        """Get all dates that have published khutbas."""
        result = await self.session.execute(
            select(Khutba.date)
            .where(Khutba.status == KhutbaStatus.PUBLISHED)
            .distinct()
            .order_by(Khutba.date.desc())
        )
        return [row[0] for row in result.all()]

    async def get_khutba_by_date(self, khutba_date: date) -> Optional[Khutba]:
        """Get published khutba by date (returns most recent if multiple)."""
        result = await self.session.execute(
            select(Khutba)
            .options(selectinload(Khutba.translations))
            .where(
                Khutba.date == khutba_date,
                Khutba.status == KhutbaStatus.PUBLISHED,
            )
            .order_by(Khutba.published_at.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()
