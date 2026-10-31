from decimal import Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.pagination import KeysetPage, KeysetParams, apply_keyset_pagination, encode_cursor
from app.models.product import ProductVariant
from app.models.quotation_template import (
    QuotationTemplate,
    QuotationTemplateLine,
    template_line_variants,
)


class QuotationTemplateRepository:
    def get_by_id(self, session: Session, template_id: UUID) -> QuotationTemplate | None:
        return session.scalar(
            select(QuotationTemplate)
            .options(
                selectinload(QuotationTemplate.plan),
                selectinload(QuotationTemplate.lines).selectinload(QuotationTemplateLine.product),
                selectinload(QuotationTemplate.lines).selectinload(
                    QuotationTemplateLine.selected_variants
                ),
            )
            .where(QuotationTemplate.id == template_id)
        )

    def get_by_name(self, session: Session, name: str) -> QuotationTemplate | None:
        return session.scalar(select(QuotationTemplate).where(QuotationTemplate.name == name))

    def list_templates(
        self,
        session: Session,
        params: KeysetParams,
        q: str | None = None,
        is_active: bool | None = None,
    ) -> KeysetPage[QuotationTemplate]:
        query = select(QuotationTemplate).options(
            selectinload(QuotationTemplate.plan),
            selectinload(QuotationTemplate.lines),
        )

        if is_active is not None:
            query = query.where(QuotationTemplate.is_active == is_active)

        if q and q.strip():
            search = f"%{q.strip().lower()}%"
            query = query.where(QuotationTemplate.name.ilike(search))

        sort_column = QuotationTemplate.created_at
        if params.sort_by == "name":
            sort_column = QuotationTemplate.name

        paginated_query = apply_keyset_pagination(
            query=query,
            model=QuotationTemplate,
            sort_column=sort_column,
            params=params,
        )

        results = list(session.scalars(paginated_query).all())
        has_more = len(results) > params.limit
        items = results[: params.limit]

        next_cursor = None
        if has_more and items:
            last_item = items[-1]
            last_val = getattr(last_item, sort_column.key)
            next_cursor = encode_cursor(last_val, last_item.id)

        return KeysetPage(items=items, next_cursor=next_cursor, has_more=has_more)

    def create_template(
        self,
        session: Session,
        name: str,
        plan_id: UUID,
        validity_days: int = 30,
        description: str | None = None,
    ) -> QuotationTemplate:
        template = QuotationTemplate(
            name=name,
            plan_id=plan_id,
            validity_days=validity_days,
            description=description,
            is_active=True,
        )
        session.add(template)
        session.flush()
        return template

    def update_template(
        self,
        session: Session,
        template: QuotationTemplate,
        name: str | None = None,
        plan_id: UUID | None = None,
        validity_days: int | None = None,
        description: str | None = None,
    ) -> QuotationTemplate:
        if name is not None:
            template.name = name
        if plan_id is not None:
            template.plan_id = plan_id
        if validity_days is not None:
            template.validity_days = validity_days
        if description is not None:
            template.description = description
        session.flush()
        return template

    def archive_template(self, session: Session, template: QuotationTemplate) -> QuotationTemplate:
        template.is_active = False
        session.flush()
        return template

    def restore_template(self, session: Session, template: QuotationTemplate) -> QuotationTemplate:
        template.is_active = True
        session.flush()
        return template

    def duplicate_template(
        self, session: Session, source_template: QuotationTemplate, new_name: str
    ) -> QuotationTemplate:
        new_template = QuotationTemplate(
            name=new_name,
            plan_id=source_template.plan_id,
            validity_days=source_template.validity_days,
            description=source_template.description,
            is_active=True,
        )
        session.add(new_template)
        session.flush()

        for line in source_template.lines:
            new_line = QuotationTemplateLine(
                template_id=new_template.id,
                product_id=line.product_id,
                quantity=line.quantity,
                unit_price_override=line.unit_price_override,
                sort_order=line.sort_order,
            )
            new_line.selected_variants = list(line.selected_variants)
            session.add(new_line)

        session.flush()
        # Return reloaded with relationships
        return self.get_by_id(session, new_template.id) or new_template

    def find_active_templates_referencing_product(
        self, session: Session, product_id: UUID
    ) -> list[str]:
        query = (
            select(QuotationTemplate.name)
            .join(QuotationTemplateLine, QuotationTemplateLine.template_id == QuotationTemplate.id)
            .where(
                QuotationTemplate.is_active.is_(True),
                QuotationTemplateLine.product_id == product_id,
            )
            .distinct()
        )
        return list(session.scalars(query).all())

    def find_active_templates_referencing_variant(
        self, session: Session, variant_id: UUID
    ) -> list[str]:
        query = (
            select(QuotationTemplate.name)
            .join(QuotationTemplateLine, QuotationTemplateLine.template_id == QuotationTemplate.id)
            .join(
                template_line_variants,
                template_line_variants.c.line_id == QuotationTemplateLine.id,
            )
            .where(
                QuotationTemplate.is_active.is_(True),
                template_line_variants.c.variant_id == variant_id,
            )
            .distinct()
        )
        return list(session.scalars(query).all())

    def find_active_templates_referencing_plan(self, session: Session, plan_id: UUID) -> list[str]:
        query = (
            select(QuotationTemplate.name)
            .where(
                QuotationTemplate.is_active.is_(True),
                QuotationTemplate.plan_id == plan_id,
            )
            .distinct()
        )
        return list(session.scalars(query).all())

    def get_line_by_id(self, session: Session, line_id: UUID) -> QuotationTemplateLine | None:
        return session.scalar(
            select(QuotationTemplateLine)
            .options(
                selectinload(QuotationTemplateLine.product),
                selectinload(QuotationTemplateLine.selected_variants),
            )
            .where(QuotationTemplateLine.id == line_id)
        )

    def add_line(
        self,
        session: Session,
        template_id: UUID,
        product_id: UUID,
        quantity: int,
        unit_price_override: Decimal | None = None,
        sort_order: int = 0,
        variant_ids: list[UUID] | None = None,
    ) -> QuotationTemplateLine:
        line = QuotationTemplateLine(
            template_id=template_id,
            product_id=product_id,
            quantity=quantity,
            unit_price_override=unit_price_override,
            sort_order=sort_order,
        )
        if variant_ids:
            variants = list(
                session.scalars(
                    select(ProductVariant).where(ProductVariant.id.in_(variant_ids))
                ).all()
            )
            line.selected_variants = variants

        session.add(line)
        session.flush()
        return line

    def update_line(
        self,
        session: Session,
        line: QuotationTemplateLine,
        quantity: int | None = None,
        unit_price_override: Decimal | None = None,
        clear_unit_price_override: bool = False,
        sort_order: int | None = None,
        variant_ids: list[UUID] | None = None,
    ) -> QuotationTemplateLine:
        if quantity is not None:
            line.quantity = quantity
        if clear_unit_price_override:
            line.unit_price_override = None
        elif unit_price_override is not None:
            line.unit_price_override = unit_price_override
        if sort_order is not None:
            line.sort_order = sort_order

        if variant_ids is not None:
            variants = list(
                session.scalars(
                    select(ProductVariant).where(ProductVariant.id.in_(variant_ids))
                ).all()
            )
            line.selected_variants = variants

        session.flush()
        return line

    def delete_line(self, session: Session, line: QuotationTemplateLine) -> None:
        session.delete(line)
        session.flush()

    def reorder_lines(
        self, session: Session, template_id: UUID, line_ids_in_order: list[UUID]
    ) -> list[QuotationTemplateLine]:
        lines = list(
            session.scalars(
                select(QuotationTemplateLine).where(
                    QuotationTemplateLine.template_id == template_id
                )
            ).all()
        )
        line_map = {line.id: line for line in lines}
        for order, line_id in enumerate(line_ids_in_order):
            if line_id in line_map:
                line_map[line_id].sort_order = order
        session.flush()
        return sorted(lines, key=lambda line: line.sort_order)


quotation_template_repo = QuotationTemplateRepository()
