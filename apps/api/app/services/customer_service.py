import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import ConflictError, NotFoundError, ValidationError
from app.core.pagination import KeysetParams, KeysetResponse
from app.core.security import generate_secure_token, hash_token
from app.models.customer import Customer
from app.models.invitation import Invitation
from app.models.subscription import Subscription, SubscriptionStatus
from app.repositories.audit_repo import audit_repo
from app.repositories.customer_repo import customer_repo
from app.services.email.email_service import email_service


class CustomerService:
    def list_customers(
        self,
        session: Session,
        params: KeysetParams,
        is_active: bool | None = None,
        has_portal_login: bool | None = None,
        q: str | None = None,
    ) -> KeysetResponse[Customer]:
        return customer_repo.list_customers(
            session=session,
            params=params,
            is_active=is_active,
            has_portal_login=has_portal_login,
            q=q,
        )

    def get_customer(self, session: Session, customer_id: uuid.UUID) -> Customer:
        customer = customer_repo.get_by_id(session, customer_id)
        if not customer:
            raise NotFoundError(f"Customer with ID {customer_id} not found")
        return customer

    def create_customer(
        self,
        session: Session,
        name: str,
        email: str,
        company_name: str | None = None,
        phone: str | None = None,
        billing_address: dict[str, Any] | None = None,
        tax_id: str | None = None,
        notes: str | None = None,
        user_id: uuid.UUID | None = None,
        actor_user_id: uuid.UUID | None = None,
    ) -> Customer:
        normalized_email = email.strip().lower()
        if not name or not name.strip():
            raise ValidationError(
                message="Customer name is required", details=["name cannot be empty"]
            )
        if not normalized_email:
            raise ValidationError(
                message="Customer email is required", details=["email cannot be empty"]
            )

        # Check unique active email
        existing = customer_repo.get_by_email(session, normalized_email, active_only=True)
        if existing:
            raise ConflictError(
                f"An active customer with email '{normalized_email}' already exists",
                code="CUSTOMER_EMAIL_CONFLICT",
            )

        customer = customer_repo.create(
            session=session,
            name=name,
            email=normalized_email,
            company_name=company_name,
            phone=phone,
            billing_address=billing_address,
            tax_id=tax_id,
            notes=notes,
            user_id=user_id,
            created_by=actor_user_id,
        )

        audit_repo.record(
            session=session,
            actor_user_id=actor_user_id,
            action="customer.created",
            entity_type="customer",
            entity_id=str(customer.id),
            metadata={
                "name": customer.name,
                "email": customer.email,
                "company_name": customer.company_name,
            },
        )
        return customer

    def update_customer(
        self,
        session: Session,
        customer_id: uuid.UUID,
        name: str | None = None,
        email: str | None = None,
        company_name: str | None = None,
        phone: str | None = None,
        billing_address: dict[str, Any] | None = None,
        tax_id: str | None = None,
        notes: str | None = None,
        actor_user_id: uuid.UUID | None = None,
    ) -> Customer:
        customer = self.get_customer(session, customer_id)
        before_state = {
            "name": customer.name,
            "email": customer.email,
            "company_name": customer.company_name,
            "phone": customer.phone,
            "tax_id": customer.tax_id,
        }

        if email is not None:
            normalized_email = email.strip().lower()
            if normalized_email != customer.email:
                existing = customer_repo.get_by_email(session, normalized_email, active_only=True)
                if existing and existing.id != customer.id:
                    raise ConflictError(
                        f"An active customer with email '{normalized_email}' already exists",
                        code="CUSTOMER_EMAIL_CONFLICT",
                    )
        else:
            normalized_email = None

        updated = customer_repo.update(
            session=session,
            customer=customer,
            name=name,
            email=normalized_email,
            company_name=company_name,
            phone=phone,
            billing_address=billing_address,
            tax_id=tax_id,
            notes=notes,
        )

        after_state = {
            "name": updated.name,
            "email": updated.email,
            "company_name": updated.company_name,
            "phone": updated.phone,
            "tax_id": updated.tax_id,
        }

        audit_repo.record(
            session=session,
            actor_user_id=actor_user_id,
            action="customer.updated",
            entity_type="customer",
            entity_id=str(updated.id),
            metadata={"before": before_state, "after": after_state},
        )
        return updated

    def archive_customer(
        self, session: Session, customer_id: uuid.UUID, actor_user_id: uuid.UUID | None = None
    ) -> Customer:
        customer = self.get_customer(session, customer_id)
        if not customer.is_active:
            return customer

        # Referential conflict check: cannot archive if customer has
        # active or confirmed subscriptions
        active_subs = (
            session.execute(
                select(Subscription.number).where(
                    Subscription.customer_id == customer.id,
                    Subscription.status.in_(
                        [SubscriptionStatus.ACTIVE.value, SubscriptionStatus.CONFIRMED.value]
                    ),
                )
            )
            .scalars()
            .all()
        )
        if active_subs:
            sub_list = ", ".join(active_subs[:5])
            raise ConflictError(
                f"Cannot archive customer '{customer.name}' because they "
                f"have active subscriptions: {sub_list}",
                code="CUSTOMER_HAS_ACTIVE_SUBSCRIPTIONS",
            )

        archived = customer_repo.archive(session, customer)
        audit_repo.record(
            session=session,
            actor_user_id=actor_user_id,
            action="customer.archived",
            entity_type="customer",
            entity_id=str(archived.id),
        )
        return archived

    def restore_customer(
        self,
        session: Session,
        customer_id: uuid.UUID,
        actor_user_id: uuid.UUID | None = None,
    ) -> Customer:
        customer = self.get_customer(session, customer_id)
        if customer.is_active:
            return customer

        # Check for email conflict when restoring
        existing = customer_repo.get_by_email(session, customer.email, active_only=True)
        if existing and existing.id != customer.id:
            raise ConflictError(
                f"Cannot restore customer because active customer '{existing.name}' "
                f"already uses '{customer.email}'",
                code="CUSTOMER_EMAIL_CONFLICT",
            )

        restored = customer_repo.restore(session, customer)
        audit_repo.record(
            session=session,
            actor_user_id=actor_user_id,
            action="customer.restored",
            entity_type="customer",
            entity_id=str(restored.id),
        )
        return restored

    def send_portal_invitation(
        self, session: Session, customer_id: uuid.UUID, actor_user_id: uuid.UUID | None = None
    ) -> dict[str, Any]:
        """
        Sends an invitation to the customer to activate their self-service portal account.
        """
        customer = self.get_customer(session, customer_id)
        if not customer.is_active:
            raise ValidationError(
                message="Cannot send portal invitation to an archived customer",
                details=["Customer must be active to receive portal invitation"],
            )

        if customer.user_id is not None:
            raise ConflictError(
                f"Customer '{customer.name}' is already linked to a portal user account",
                code="CUSTOMER_ALREADY_LINKED",
            )

        # Revoke any prior unaccepted invitations for this email/customer
        prior_invites = (
            session.execute(
                select(Invitation).where(
                    func.lower(Invitation.email) == customer.email.lower(),
                    Invitation.accepted_at.is_(None),
                    Invitation.revoked_at.is_(None),
                )
            )
            .scalars()
            .all()
        )
        now = datetime.now(UTC)
        for inv in prior_invites:
            inv.revoked_at = now
            session.add(inv)

        raw_token = generate_secure_token()
        token_hash = hash_token(raw_token)
        expires_at = now + timedelta(days=7)

        invite = Invitation(
            email=customer.email.lower(),
            role="customer",
            full_name=customer.name,
            token_hash=token_hash,
            invited_by=actor_user_id,
            expires_at=expires_at,
            customer_id=customer.id,
        )
        session.add(invite)
        session.flush()

        email_service.enqueue(
            session=session,
            to_email=customer.email,
            template="portal_invite",
            subject="Access Your Brightloop Customer Portal",
            context={
                "name": customer.name,
                "email": customer.email,
                "token": raw_token,
                "frontend_url": settings.FRONTEND_URL,
            },
        )

        audit_repo.record(
            session=session,
            actor_user_id=actor_user_id,
            action="customer.portal_invitation_sent",
            entity_type="customer",
            entity_id=str(customer.id),
            metadata={"invitation_id": str(invite.id), "email": customer.email},
        )

        return {
            "invitation_id": str(invite.id),
            "id": str(invite.id),
            "email": customer.email,
            "role": "customer",
            "status": "pending",
            "expires_at": expires_at.isoformat(),
        }


customer_service = CustomerService()
