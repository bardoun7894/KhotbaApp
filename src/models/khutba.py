import enum
from datetime import datetime, date
from typing import Optional, List

from sqlalchemy import String, Text, ForeignKey, Enum, Date, DateTime, BigInteger
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base


class KhutbaStatus(enum.Enum):
    DRAFT = "draft"
    PUBLISHED = "published"


class Khutba(Base):
    __tablename__ = "khutbas"

    id: Mapped[int] = mapped_column(primary_key=True)
    mosque_id: Mapped[Optional[int]] = mapped_column(ForeignKey("mosques.id"), nullable=True)
    date: Mapped[date] = mapped_column(Date, nullable=False)
    title_ar: Mapped[str] = mapped_column(String(500), nullable=False)
    text_ar: Mapped[str] = mapped_column(Text, nullable=False)
    summary_ar: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[KhutbaStatus] = mapped_column(
        Enum(KhutbaStatus), default=KhutbaStatus.DRAFT
    )
    created_by_khatib_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    published_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    translations: Mapped[List["KhutbaTranslation"]] = relationship(
        back_populates="khutba", cascade="all, delete-orphan"
    )
    mosque: Mapped[Optional["Mosque"]] = relationship(back_populates="khutbas")

    def __repr__(self):
        return f"<Khutba(id={self.id}, date={self.date}, title={self.title_ar[:30]}...)>"


class KhutbaTranslation(Base):
    __tablename__ = "khutba_translations"

    id: Mapped[int] = mapped_column(primary_key=True)
    khutba_id: Mapped[int] = mapped_column(ForeignKey("khutbas.id"), nullable=False)
    language_code: Mapped[str] = mapped_column(String(10), nullable=False)
    title_translated: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    text_full_translated: Mapped[str] = mapped_column(Text, nullable=False)
    summary_translated: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    khutba: Mapped["Khutba"] = relationship(back_populates="translations")

    def __repr__(self):
        return f"<KhutbaTranslation(id={self.id}, lang={self.language_code})>"


class AuthorizedKhatib(Base):
    """Store authorized Khatibs in database for management via Telegram."""
    __tablename__ = "authorized_khatibs"

    id: Mapped[int] = mapped_column(primary_key=True)
    mosque_id: Mapped[Optional[int]] = mapped_column(ForeignKey("mosques.id"), nullable=True)
    telegram_user_id: Mapped[int] = mapped_column(BigInteger, unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    username: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    added_by: Mapped[int] = mapped_column(BigInteger, nullable=False)
    added_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    is_active: Mapped[bool] = mapped_column(default=True)

    mosque: Mapped[Optional["Mosque"]] = relationship(back_populates="khatibs")

    def __repr__(self):
        return f"<AuthorizedKhatib(id={self.id}, name={self.name}, tg_id={self.telegram_user_id})>"
