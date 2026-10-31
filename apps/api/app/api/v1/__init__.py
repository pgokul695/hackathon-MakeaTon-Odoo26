from fastapi import APIRouter

from app.api.v1.admin import router as admin_router
from app.api.v1.auth import router as auth_router
from app.api.v1.catalog_lookups import router as catalog_lookups_router
from app.api.v1.customers import router as customers_router
from app.api.v1.dashboard import router as dashboard_router
from app.api.v1.discounts import router as discounts_router
from app.api.v1.health import router as health_router
from app.api.v1.invoices import router as invoices_router
from app.api.v1.payment_terms import router as payment_terms_router
from app.api.v1.payments import router as payments_router
from app.api.v1.plans import router as plans_router
from app.api.v1.portal import router as portal_router
from app.api.v1.pricing import router as pricing_router
from app.api.v1.products import router as products_router
from app.api.v1.quotation_templates import router as quotation_templates_router
from app.api.v1.rbac_demo import router as rbac_demo_router
from app.api.v1.subscriptions import router as subscriptions_router
from app.api.v1.taxes import router as taxes_router
from app.api.v1.users import router as users_router
from app.api.v1.webhooks import router as webhooks_router
from app.core.config import settings

api_v1_router = APIRouter()
api_v1_router.include_router(health_router)
api_v1_router.include_router(auth_router)
api_v1_router.include_router(users_router)
api_v1_router.include_router(admin_router)

# Phase 2: Catalog & Pricing
api_v1_router.include_router(products_router)
api_v1_router.include_router(taxes_router)
api_v1_router.include_router(discounts_router)
api_v1_router.include_router(plans_router)
api_v1_router.include_router(quotation_templates_router)
api_v1_router.include_router(catalog_lookups_router)
api_v1_router.include_router(pricing_router)

# Phase 3: Customers, Payment Terms & Subscriptions
api_v1_router.include_router(customers_router)
api_v1_router.include_router(payment_terms_router)
api_v1_router.include_router(subscriptions_router)

# Phase 4 & 5: Invoices, Payments, Stripe Webhooks
api_v1_router.include_router(invoices_router)
api_v1_router.include_router(payments_router)
api_v1_router.include_router(webhooks_router)

# Phase 6 & 7: Customer Portal & Dashboard
api_v1_router.include_router(portal_router)
api_v1_router.include_router(dashboard_router)

# Mount RBAC demo routes in non-production environments
if settings.ENVIRONMENT != "production":
    api_v1_router.include_router(rbac_demo_router)

__all__ = ["api_v1_router"]
