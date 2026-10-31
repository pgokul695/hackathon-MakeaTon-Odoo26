"""
Repository module exports.
"""

from app.repositories.audit_repo import AuditRepository
from app.repositories.customer_repo import CustomerRepository, customer_repo
from app.repositories.discount_repo import DiscountRepository, discount_repo
from app.repositories.invitation_repo import InvitationRepository, invitation_repo
from app.repositories.invoice_repo import InvoiceRepository, invoice_repo
from app.repositories.outbox_repo import OutboxRepository, outbox_repo
from app.repositories.payment_repo import PaymentRepository, payment_repo
from app.repositories.payment_term_repo import PaymentTermRepository, payment_term_repo
from app.repositories.plan_repo import PlanRepository, plan_repo
from app.repositories.product_repo import ProductRepository, product_repo
from app.repositories.quotation_template_repo import (
    QuotationTemplateRepository,
    quotation_template_repo,
)
from app.repositories.subscription_repo import SubscriptionRepository, subscription_repo
from app.repositories.tax_repo import TaxRepository, tax_repo
from app.repositories.token_repo import TokenRepository, token_repo
from app.repositories.user_repo import UserRepository, user_repo

audit_repo = AuditRepository()

__all__ = [
    "AuditRepository",
    "CustomerRepository",
    "DiscountRepository",
    "InvitationRepository",
    "InvoiceRepository",
    "OutboxRepository",
    "PaymentRepository",
    "PaymentTermRepository",
    "PlanRepository",
    "ProductRepository",
    "QuotationTemplateRepository",
    "SubscriptionRepository",
    "TaxRepository",
    "TokenRepository",
    "UserRepository",
    "audit_repo",
    "customer_repo",
    "discount_repo",
    "invitation_repo",
    "invoice_repo",
    "outbox_repo",
    "payment_repo",
    "payment_term_repo",
    "plan_repo",
    "product_repo",
    "quotation_template_repo",
    "subscription_repo",
    "tax_repo",
    "token_repo",
    "user_repo",
]
