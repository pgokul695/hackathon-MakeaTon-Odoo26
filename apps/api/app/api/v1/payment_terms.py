import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_permissions
from app.core.errors import ConflictError, NotFoundError
from app.core.permissions import Permission
from app.models.user import User
from app.repositories.audit_repo import audit_repo
from app.repositories.payment_term_repo import payment_term_repo
from app.schemas.payment_term import (
    PaymentTermCreateRequest,
    PaymentTermResponse,
    PaymentTermUpdateRequest,
)

router = APIRouter(prefix="/payment-terms", tags=["Payment Terms"])


@router.get(
    "",
    response_model=list[PaymentTermResponse],
    dependencies=[Depends(require_permissions(Permission.PAYMENT_TERM_READ))],
)
def list_payment_terms(
    active_only: bool = True,
    db: Session = Depends(get_db),
) -> list[PaymentTermResponse]:
    terms = payment_term_repo.list_all(db, active_only=active_only)
    return [PaymentTermResponse.model_validate(t) for t in terms]


@router.post(
    "",
    response_model=PaymentTermResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_payment_term(
    payload: PaymentTermCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.PAYMENT_TERM_WRITE)),
) -> PaymentTermResponse:
    existing = payment_term_repo.get_by_name(db, payload.name)
    if existing:
        raise ConflictError(f"Payment term '{payload.name}' already exists")

    term = payment_term_repo.create(db, name=payload.name, days_due=payload.days_due)
    audit_repo.record(
        session=db,
        actor_user_id=current_user.id,
        action="payment_term.created",
        entity_type="payment_term",
        entity_id=str(term.id),
        metadata={"name": term.name, "days_due": term.days_due},
    )
    db.commit()
    return PaymentTermResponse.model_validate(term)


@router.get(
    "/{term_id}",
    response_model=PaymentTermResponse,
    dependencies=[Depends(require_permissions(Permission.PAYMENT_TERM_READ))],
)
def get_payment_term(
    term_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> PaymentTermResponse:
    term = payment_term_repo.get_by_id(db, term_id)
    if not term:
        raise NotFoundError(f"Payment term with ID {term_id} not found")
    return PaymentTermResponse.model_validate(term)


@router.patch(
    "/{term_id}",
    response_model=PaymentTermResponse,
)
def update_payment_term(
    term_id: uuid.UUID,
    payload: PaymentTermUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.PAYMENT_TERM_WRITE)),
) -> PaymentTermResponse:
    term = payment_term_repo.get_by_id(db, term_id)
    if not term:
        raise NotFoundError(f"Payment term with ID {term_id} not found")

    if payload.name and payload.name.strip().lower() != term.name.lower():
        existing = payment_term_repo.get_by_name(db, payload.name)
        if existing and existing.id != term.id:
            raise ConflictError(f"Payment term '{payload.name}' already exists")

    updated = payment_term_repo.update(
        session=db,
        term=term,
        name=payload.name,
        days_due=payload.days_due,
        is_active=payload.is_active,
    )
    audit_repo.record(
        session=db,
        actor_user_id=current_user.id,
        action="payment_term.updated",
        entity_type="payment_term",
        entity_id=str(updated.id),
    )
    db.commit()
    return PaymentTermResponse.model_validate(updated)
