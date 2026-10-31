import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.payment_term import PaymentTerm


class PaymentTermRepository:
    def get_by_id(self, session: Session, term_id: uuid.UUID) -> PaymentTerm | None:
        return session.get(PaymentTerm, term_id)

    def get_by_name(self, session: Session, name: str) -> PaymentTerm | None:
        return (
            session.execute(select(PaymentTerm).where(PaymentTerm.name.ilike(name.strip())))
            .scalars()
            .first()
        )

    def list_all(self, session: Session, active_only: bool = True) -> list[PaymentTerm]:
        stmt = select(PaymentTerm).order_by(PaymentTerm.days_due.asc(), PaymentTerm.name.asc())
        if active_only:
            stmt = stmt.where(PaymentTerm.is_active.is_(True))
        return list(session.execute(stmt).scalars().all())

    def create(self, session: Session, name: str, days_due: int) -> PaymentTerm:
        term = PaymentTerm(
            name=name.strip(),
            days_due=max(0, days_due),
            is_active=True,
        )
        session.add(term)
        session.flush()
        return term

    def update(
        self,
        session: Session,
        term: PaymentTerm,
        name: str | None = None,
        days_due: int | None = None,
        is_active: bool | None = None,
    ) -> PaymentTerm:
        if name is not None:
            term.name = name.strip()
        if days_due is not None:
            term.days_due = max(0, days_due)
        if is_active is not None:
            term.is_active = is_active
        session.add(term)
        session.flush()
        return term


payment_term_repo = PaymentTermRepository()
