from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import MoneyStr, PercentStr


class LookupProductItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    type: str
    sales_price: MoneyStr


class LookupPlanItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    price: MoneyStr
    billing_period: str
    min_quantity: int


class LookupTaxItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    rate_percent: PercentStr
    price_included: bool
    scope: str


class CatalogLookupsResponse(BaseModel):
    products: list[LookupProductItem] = Field(default_factory=list)
    plans: list[LookupPlanItem] = Field(default_factory=list)
    taxes: list[LookupTaxItem] = Field(default_factory=list)
