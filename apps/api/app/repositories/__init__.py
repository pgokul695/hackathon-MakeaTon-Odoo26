"""
Repository module exports.
"""

from app.repositories.audit_repo import AuditRepository
from app.repositories.discount_repo import DiscountRepository
from app.repositories.invitation_repo import InvitationRepository
from app.repositories.outbox_repo import OutboxRepository
from app.repositories.plan_repo import PlanRepository
from app.repositories.product_repo import ProductRepository
from app.repositories.quotation_template_repo import QuotationTemplateRepository
from app.repositories.tax_repo import TaxRepository
from app.repositories.token_repo import TokenRepository
from app.repositories.user_repo import UserRepository

user_repo = UserRepository()
token_repo = TokenRepository()
invitation_repo = InvitationRepository()
outbox_repo = OutboxRepository()
audit_repo = AuditRepository()
product_repo = ProductRepository()
tax_repo = TaxRepository()
discount_repo = DiscountRepository()
plan_repo = PlanRepository()
quotation_template_repo = QuotationTemplateRepository()

__all__ = [
    "AuditRepository",
    "DiscountRepository",
    "InvitationRepository",
    "OutboxRepository",
    "PlanRepository",
    "ProductRepository",
    "QuotationTemplateRepository",
    "TaxRepository",
    "TokenRepository",
    "UserRepository",
    "audit_repo",
    "discount_repo",
    "invitation_repo",
    "outbox_repo",
    "plan_repo",
    "product_repo",
    "quotation_template_repo",
    "tax_repo",
    "token_repo",
    "user_repo",
]
