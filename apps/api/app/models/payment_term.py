from sqlalchemy import Boolean, CheckConstraint, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import BaseModel


class PaymentTerm(BaseModel):
    __tablename__ = "payment_terms"

    name: Mapped[str] = mapped_column(String(100), nullable=False)
    days_due: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)

    __table_args__ = (
        CheckConstraint("days_due >= 0", name="chk_payment_terms_days_due_non_negative"),
    )
