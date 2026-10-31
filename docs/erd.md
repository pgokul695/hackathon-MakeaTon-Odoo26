# Brightloop Subscription Management Platform &bull; Entity Relationship Diagram (Catalog & Core)

This document visualizes the database schema for Brightloop's core platform and Phase 2 catalog models.

```mermaid
erDiagram
    users ||--o| customer_profiles : "1:1 profile"
    users ||--o{ refresh_tokens : "owns sessions"
    users ||--o{ password_reset_tokens : "requests"
    users ||--o{ email_verification_tokens : "receives"
    users ||--o{ invitations : "invites (admin)"
    users ||--o{ audit_log : "actor"

    products ||--o{ product_variants : "has variants"
    products ||--o{ product_taxes : "associated specific taxes"
    taxes ||--o{ product_taxes : "links products"

    discounts ||--o{ discount_products : "applies to products"
    products ||--o{ discount_products : "discounted by"

    plans ||--o{ quotation_templates : "assigned to template"
    quotation_templates ||--o{ quotation_template_lines : "contains lines (CASCADE)"
    products ||--o{ quotation_template_lines : "referenced by line (RESTRICT)"
    quotation_template_lines ||--o{ template_line_variants : "specifies variants"
    product_variants ||--o{ template_line_variants : "selected variant"

    users {
        uuid id PK
        string email UK "lowercased unique"
        string password_hash
        string full_name
        string role "admin | staff | customer"
        boolean is_active
        timestamp email_verified_at
        timestamp last_login_at
        integer failed_login_count
        timestamp locked_until
        timestamp created_at
        timestamp updated_at
    }

    customer_profiles {
        uuid id PK
        uuid user_id FK,UK "RESTRICT"
        string company_name
        string phone
        jsonb billing_address
        string tax_id
        timestamp created_at
        timestamp updated_at
    }

    products {
        uuid id PK
        string name "indexed, pg_trgm GIN"
        string sku UK "nullable"
        string type "software | add_on | service | goods"
        numeric sales_price ">= 0"
        numeric cost_price ">= 0"
        text notes
        boolean is_active
        timestamp created_at
        timestamp updated_at
    }

    product_variants {
        uuid id PK
        uuid product_id FK "RESTRICT"
        string attribute "e.g. Brand"
        string value "e.g. Odoo"
        numeric extra_price "+/- adjustment"
        boolean is_active
        timestamp created_at
        timestamp updated_at
    }

    taxes {
        uuid id PK
        string name "e.g. GST 18%"
        numeric rate_percent "0 - 100"
        boolean price_included "inclusive flag"
        string scope "all | product_types | specific_products"
        jsonb product_types "applicable types when scope=product_types"
        boolean is_active
        timestamp created_at
        timestamp updated_at
    }

    product_taxes {
        uuid tax_id PK,FK "CASCADE"
        uuid product_id PK,FK "RESTRICT"
    }

    discounts {
        uuid id PK
        string name
        string type "fixed | percentage"
        numeric value "> 0 or % <= 100"
        numeric min_purchase_amount "nullable, >= 0"
        integer min_quantity "nullable, >= 1"
        date start_date
        date end_date ">= start_date"
        integer usage_limit "nullable, >= 1"
        integer times_used "default 0"
        string applies_to "products | subscription"
        boolean is_active
        timestamp created_at
        timestamp updated_at
    }

    discount_products {
        uuid discount_id PK,FK "CASCADE"
        uuid product_id PK,FK "RESTRICT"
    }

    plans {
        uuid id PK
        string name
        text description
        numeric price "recurring fee >= 0"
        string billing_period "daily | weekly | monthly | yearly"
        integer min_quantity ">= 1"
        date available_from "nullable"
        date available_to "nullable"
        boolean auto_close
        boolean closable
        boolean pausable
        boolean renewable
        boolean is_active
        timestamp created_at
        timestamp updated_at
    }

    quotation_templates {
        uuid id PK
        string name
        text description
        integer validity_days ">= 1"
        uuid plan_id FK "RESTRICT"
        boolean is_active
        timestamp created_at
        timestamp updated_at
    }

    quotation_template_lines {
        uuid id PK
        uuid template_id FK "CASCADE"
        uuid product_id FK "RESTRICT"
        integer quantity ">= 1 and >= plan.min_quantity"
        numeric unit_price_override "nullable, >= 0"
        integer sort_order
        timestamp created_at
        timestamp updated_at
    }

    template_line_variants {
        uuid line_id PK,FK "CASCADE"
        uuid variant_id PK,FK "RESTRICT"
    }
```
