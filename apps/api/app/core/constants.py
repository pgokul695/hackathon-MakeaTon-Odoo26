"""
Constants used across the Brightloop application.
"""

APP_NAME = "Brightloop"
API_V1_STR = "/api/v1"

# Subscription States
SUBSCRIPTION_STATUSES = [
    "draft",
    "quotation",
    "confirmed",
    "active",
    "paused",
    "closed",
]

# Invoice States
INVOICE_STATUSES = [
    "draft",
    "confirmed",
    "paid",
    "cancelled",
    "overdue",
]
