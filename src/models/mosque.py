from datetime import datetime
from typing import List, Optional

from sqlalchemy import String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base


class Mosque(Base):
    __tablename__ = "mosques"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    code: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)  # e.g. "masjid-al-noor"
    address: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(default=datetime.utcnow)

    # Relationships are defined nicely with string forward references to avoid circular imports
    khutbas: Mapped[List["Khutba"]] = relationship(back_populates="mosque", cascade="all, delete-orphan")
    khatibs: Mapped[List["AuthorizedKhatib"]] = relationship(back_populates="mosque")

    def __repr__(self):
        return f"<Mosque(id={self.id}, name={self.name})>"
