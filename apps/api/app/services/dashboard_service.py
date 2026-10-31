import uuid
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

from dateutil.relativedelta import relativedelta
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.clock import clock
from app.models.customer import Customer
from app.models.dashboard import DailyMetrics
from app.models.invoice import Invoice, InvoiceStatus
from app.models.payment import Payment, PaymentStatus
from app.models.plan import Plan
from app.models.subscription import Subscription, SubscriptionStatus


class DashboardService:
    def normalize_mrr(self, amount_or_period: Any, period_or_amount: Any) -> Decimal:
        """
        Normalizes any recurring billing period to monthly:
        - daily: x 30
        - weekly: x 52 / 12
        - monthly: x 1
        - yearly: / 12
        """
        if isinstance(amount_or_period, (Decimal, int, float)) or (
            isinstance(amount_or_period, str) and not hasattr(amount_or_period, "lower")
        ) or (
            isinstance(amount_or_period, str) and amount_or_period.replace(".", "", 1).isdigit()
        ):
            amount = Decimal(str(amount_or_period))
            p = (
                period_or_amount.value
                if hasattr(period_or_amount, "value")
                else str(period_or_amount)
            ).lower()
        else:
            amount = Decimal(str(period_or_amount))
            p = (
                amount_or_period.value
                if hasattr(amount_or_period, "value")
                else str(amount_or_period)
            ).lower()

        if p == "daily":
            return amount * Decimal("30")
        elif p == "weekly":
            return (amount * Decimal("52")) / Decimal("12")
        elif p == "yearly":
            return amount / Decimal("12")
        else:  # monthly
            return amount

    def get_date_range(
        self,
        preset: str = "this_month",
        start: date | None = None,
        end: date | None = None,
    ) -> tuple[date, date, date, date]:
        """
        Returns (current_start, current_end, previous_start, previous_end)
        for delta comparisons.
        """
        today = clock.today()

        if preset == "today":
            c_start = today
            c_end = today
            duration = timedelta(days=1)
        elif preset == "7d":
            c_start = today - timedelta(days=7)
            c_end = today
            duration = timedelta(days=7)
        elif preset == "30d":
            c_start = today - timedelta(days=30)
            c_end = today
            duration = timedelta(days=30)
        elif preset == "last_month":
            first_this_month = today.replace(day=1)
            last_month_end = first_this_month - timedelta(days=1)
            c_start = last_month_end.replace(day=1)
            c_end = last_month_end
            duration = c_end - c_start + timedelta(days=1)
        elif preset == "this_quarter":
            quarter = (today.month - 1) // 3
            c_start = date(today.year, 3 * quarter + 1, 1)
            c_end = today
            duration = c_end - c_start + timedelta(days=1)
        elif preset == "this_year":
            c_start = date(today.year, 1, 1)
            c_end = today
            duration = c_end - c_start + timedelta(days=1)
        elif preset == "custom" and start and end:
            c_start = start
            c_end = end
            duration = c_end - c_start + timedelta(days=1)
        else:  # this_month default
            c_start = today.replace(day=1)
            c_end = today
            duration = c_end - c_start + timedelta(days=1)

        p_end = c_start - timedelta(days=1)
        p_start = p_end - duration + timedelta(days=1)

        return c_start, c_end, p_start, p_end

    def get_overview(
        self,
        db: Session,
        date_from: date,
        date_to: date,
        prev_from: date,
        prev_to: date,
        plan_id: uuid.UUID | None = None,
        customer_id: uuid.UUID | None = None,
    ) -> dict[str, Any]:
        today = clock.today()

        # 1. Active Subscriptions & MRR
        subs_query = (
            select(Subscription)
            .join(Plan)
            .where(
                Subscription.status == SubscriptionStatus.ACTIVE.value,
                Subscription.is_paused.is_(False),
            )
        )
        if plan_id:
            subs_query = subs_query.where(Subscription.plan_id == plan_id)
        if customer_id:
            subs_query = subs_query.where(Subscription.customer_id == customer_id)

        active_subs = db.execute(subs_query).scalars().all()
        active_count = len(active_subs)
        total_mrr = sum(
            (
                self.normalize_mrr(
                    s.grand_total if s.grand_total and s.grand_total > Decimal("0.00") else (s.plan.price if s.plan else Decimal("0.00")),
                    s.plan.billing_period,
                )
                for s in active_subs
            ),
            Decimal("0.00"),
        )
        total_arr = total_mrr * Decimal("12")

        # 2. Revenue Collected in current range vs previous range
        pay_curr_stmt = select(func.coalesce(func.sum(Payment.amount), Decimal("0.00"))).where(
            Payment.status == PaymentStatus.SUCCEEDED.value,
            Payment.payment_date >= date_from,
            Payment.payment_date <= date_to,
        )
        pay_prev_stmt = select(func.coalesce(func.sum(Payment.amount), Decimal("0.00"))).where(
            Payment.status == PaymentStatus.SUCCEEDED.value,
            Payment.payment_date >= prev_from,
            Payment.payment_date <= prev_to,
        )
        if customer_id:
            pay_curr_stmt = pay_curr_stmt.where(Payment.customer_id == customer_id)
            pay_prev_stmt = pay_prev_stmt.where(Payment.customer_id == customer_id)

        collected_curr = db.execute(pay_curr_stmt).scalar() or Decimal("0.00")
        collected_prev = db.execute(pay_prev_stmt).scalar() or Decimal("0.00")

        # 3. Billed in current range vs previous range
        inv_curr_stmt = select(func.coalesce(func.sum(Invoice.grand_total), Decimal("0.00"))).where(
            Invoice.status.in_([InvoiceStatus.CONFIRMED.value, InvoiceStatus.PAID.value]),
            Invoice.issue_date >= date_from,
            Invoice.issue_date <= date_to,
        )
        inv_prev_stmt = select(func.coalesce(func.sum(Invoice.grand_total), Decimal("0.00"))).where(
            Invoice.status.in_([InvoiceStatus.CONFIRMED.value, InvoiceStatus.PAID.value]),
            Invoice.issue_date >= prev_from,
            Invoice.issue_date <= prev_to,
        )
        if customer_id:
            inv_curr_stmt = inv_curr_stmt.where(Invoice.customer_id == customer_id)
            inv_prev_stmt = inv_prev_stmt.where(Invoice.customer_id == customer_id)

        billed_curr = db.execute(inv_curr_stmt).scalar() or Decimal("0.00")
        billed_prev = db.execute(inv_prev_stmt).scalar() or Decimal("0.00")

        # 4. Outstanding amount (confirmed invoices)
        out_stmt = select(func.coalesce(func.sum(Invoice.amount_due), Decimal("0.00"))).where(
            Invoice.status == InvoiceStatus.CONFIRMED.value
        )
        if customer_id:
            out_stmt = out_stmt.where(Invoice.customer_id == customer_id)
        outstanding = db.execute(out_stmt).scalar() or Decimal("0.00")

        # 5. Overdue (confirmed, due_date < today, amount_due > 0)
        overdue_stmt = select(
            func.count(Invoice.id),
            func.coalesce(func.sum(Invoice.amount_due), Decimal("0.00")),
        ).where(
            Invoice.status == InvoiceStatus.CONFIRMED.value,
            Invoice.due_date < today,
            Invoice.amount_due > 0,
        )
        if customer_id:
            overdue_stmt = overdue_stmt.where(Invoice.customer_id == customer_id)
        overdue_row = db.execute(overdue_stmt).one()
        overdue_count = int(overdue_row[0])
        overdue_amount = overdue_row[1]

        # 6. Collection Rate = collected / billed in range
        collection_rate_curr = (
            float((collected_curr / billed_curr) * Decimal("100")) if billed_curr > 0 else 0.0
        )
        collection_rate_prev = (
            float((collected_prev / billed_prev) * Decimal("100")) if billed_prev > 0 else 0.0
        )

        def _calc_delta(curr: Decimal | float, prev: Decimal | float) -> float:
            c = float(curr)
            p = float(prev)
            if p == 0:
                return 100.0 if c > 0 else 0.0
            return round(((c - p) / p) * 100.0, 1)

        return {
            "active_subscriptions": active_count,
            "mrr": f"{total_mrr:.2f}",
            "arr": f"{total_arr:.2f}",
            "revenue_collected": f"{collected_curr:.2f}",
            "revenue_delta": _calc_delta(collected_curr, collected_prev),
            "billed": f"{billed_curr:.2f}",
            "billed_delta": _calc_delta(billed_curr, billed_prev),
            "outstanding": f"{outstanding:.2f}",
            "overdue_amount": f"{overdue_amount:.2f}",
            "overdue_count": overdue_count,
            "collection_rate": round(collection_rate_curr, 1),
            "collection_rate_delta": round(collection_rate_curr - collection_rate_prev, 1),
        }

    def get_revenue_timeseries(
        self,
        db: Session,
        date_from: date,
        date_to: date,
        granularity: str = "day",
    ) -> list[dict[str, Any]]:
        """
        Billed vs Collected by day/week/month.
        """
        # Truncate date
        curr = date_from
        points = []
        while curr <= date_to:
            if granularity == "month":
                next_date = (curr + relativedelta(months=1)).replace(day=1)
                period_end = next_date - timedelta(days=1)
                label = curr.strftime("%b %Y")
            elif granularity == "week":
                next_date = curr + timedelta(days=7)
                period_end = next_date - timedelta(days=1)
                label = f"Wk {curr.strftime('%V')}"
            else:  # day
                next_date = curr + timedelta(days=1)
                period_end = curr
                label = curr.strftime("%d %b")

            p_end = min(period_end, date_to)

            billed_stmt = select(
                func.coalesce(func.sum(Invoice.grand_total), Decimal("0.00"))
            ).where(
                Invoice.status.in_([InvoiceStatus.CONFIRMED.value, InvoiceStatus.PAID.value]),
                Invoice.issue_date >= curr,
                Invoice.issue_date <= p_end,
            )
            collected_stmt = select(func.coalesce(func.sum(Payment.amount), Decimal("0.00"))).where(
                Payment.status == PaymentStatus.SUCCEEDED.value,
                Payment.payment_date >= curr,
                Payment.payment_date <= p_end,
            )

            b_val = db.execute(billed_stmt).scalar() or Decimal("0.00")
            c_val = db.execute(collected_stmt).scalar() or Decimal("0.00")

            points.append(
                {
                    "date": str(curr),
                    "label": label,
                    "billed": f"{b_val:.2f}",
                    "collected": f"{c_val:.2f}",
                }
            )
            curr = next_date

        return points

    def get_ageing_buckets(self, db: Session) -> list[dict[str, Any]]:
        """
        Overdue receivables ageing buckets:
        1-30, 31-60, 61-90, 90+ days past due.
        """
        today = clock.today()
        # Query all confirmed overdue invoices
        stmt = select(Invoice.due_date, Invoice.amount_due).where(
            Invoice.status == InvoiceStatus.CONFIRMED.value,
            Invoice.due_date < today,
            Invoice.amount_due > 0,
        )
        rows = db.execute(stmt).all()

        buckets = {
            "1-30 days": {"count": 0, "amount": Decimal("0.00")},
            "31-60 days": {"count": 0, "amount": Decimal("0.00")},
            "61-90 days": {"count": 0, "amount": Decimal("0.00")},
            "90+ days": {"count": 0, "amount": Decimal("0.00")},
        }

        for r in rows:
            due_d = r[0]
            amt = r[1]
            diff = (today - due_d).days
            if diff <= 30:
                key = "1-30 days"
            elif diff <= 60:
                key = "31-60 days"
            elif diff <= 90:
                key = "61-90 days"
            else:
                key = "90+ days"

            buckets[key]["count"] += 1
            buckets[key]["amount"] += amt

        return [
            {"bucket": k, "count": v["count"], "amount": f"{v['amount']:.2f}"}
            for k, v in buckets.items()
        ]

    def get_plan_mix(self, db: Session) -> list[dict[str, Any]]:
        stmt = (
            select(
                Plan.name,
                Plan.billing_period,
                func.count(Subscription.id).label("sub_count"),
                func.coalesce(func.sum(Subscription.grand_total), Decimal("0.00")).label(
                    "sub_total"
                ),
            )
            .join(Subscription, Plan.id == Subscription.plan_id)
            .where(
                Subscription.status == SubscriptionStatus.ACTIVE.value,
                Subscription.is_paused.is_(False),
            )
            .group_by(Plan.name, Plan.billing_period)
        )
        rows = db.execute(stmt).all()
        result = []
        for r in rows:
            name, period, cnt, tot = r
            mrr = self.normalize_mrr(tot, period)
            result.append(
                {
                    "plan_name": name,
                    "billing_period": period,
                    "count": int(cnt),
                    "mrr": f"{mrr:.2f}",
                }
            )
        return sorted(result, key=lambda x: Decimal(x["mrr"]), reverse=True)

    def get_top_customers(
        self, db: Session, date_from: date, date_to: date, limit: int = 5
    ) -> list[dict[str, Any]]:
        stmt = (
            select(
                Customer.id,
                Customer.name,
                Customer.company_name,
                func.coalesce(func.sum(Payment.amount), Decimal("0.00")).label("total_revenue"),
            )
            .join(Payment, Customer.id == Payment.customer_id)
            .where(
                Payment.status == PaymentStatus.SUCCEEDED.value,
                Payment.payment_date >= date_from,
                Payment.payment_date <= date_to,
            )
            .group_by(Customer.id, Customer.name, Customer.company_name)
            .order_by(func.sum(Payment.amount).desc())
            .limit(limit)
        )
        rows = db.execute(stmt).all()
        return [
            {
                "customer_id": str(r[0]),
                "name": r[1],
                "company_name": r[2],
                "revenue": f"{r[3]:.2f}",
            }
            for r in rows
        ]

    def get_upcoming_renewals(
        self, db: Session, days: int = 30, limit: int = 20
    ) -> list[dict[str, Any]]:
        today = clock.today()
        cutoff = today + timedelta(days=days)
        stmt = (
            select(Subscription)
            .join(Plan)
            .join(Customer)
            .where(
                Subscription.status == SubscriptionStatus.ACTIVE.value,
                Plan.renewable.is_(True),
                Subscription.expiry_date >= today,
                Subscription.expiry_date <= cutoff,
            )
            .order_by(Subscription.expiry_date.asc())
            .limit(limit)
        )
        subs = db.execute(stmt).scalars().all()
        return [
            {
                "subscription_id": str(s.id),
                "number": s.number,
                "customer_name": s.customer.name,
                "plan_name": s.plan.name,
                "expiry_date": str(s.expiry_date),
                "amount": f"{s.grand_total:.2f}",
            }
            for s in subs
        ]

    def backfill_daily_metrics(
        self,
        db: Session,
        date_from: date | None = None,
        date_to: date | None = None,
        *,
        on_date: date | None = None,
    ) -> Any:
        """
        Idempotently backfills daily_metrics table for historical dates.
        """
        start = on_date or date_from or clock.today()
        end = on_date or date_to or clock.today()

        curr = start
        count = 0
        while curr <= end:
            # Active subs & MRR on date
            active_subs_stmt = (
                select(Subscription)
                .join(Plan)
                .where(
                    Subscription.status == SubscriptionStatus.ACTIVE.value,
                    Subscription.start_date <= curr,
                    or_(Subscription.expiry_date.is_(None), Subscription.expiry_date >= curr),
                    Subscription.is_paused.is_(False),
                )
            )
            subs_on_date = db.execute(active_subs_stmt).scalars().all()
            active_cnt = len(subs_on_date)
            mrr_val = sum(
                (
                    self.normalize_mrr(
                        s.grand_total if s.grand_total and s.grand_total > Decimal("0.00") else (s.plan.price if s.plan else Decimal("0.00")),
                        s.plan.billing_period,
                    )
                    for s in subs_on_date
                ),
                Decimal("0.00"),
            )

            # Billed on date
            b_stmt = select(func.coalesce(func.sum(Invoice.grand_total), Decimal("0.00"))).where(
                Invoice.status.in_([InvoiceStatus.CONFIRMED.value, InvoiceStatus.PAID.value]),
                Invoice.issue_date == curr,
            )
            billed = db.execute(b_stmt).scalar() or Decimal("0.00")

            # Collected on date
            c_stmt = select(func.coalesce(func.sum(Payment.amount), Decimal("0.00"))).where(
                Payment.status == PaymentStatus.SUCCEEDED.value,
                Payment.payment_date == curr,
            )
            collected = db.execute(c_stmt).scalar() or Decimal("0.00")

            # Outstanding on date
            out_stmt = select(func.coalesce(func.sum(Invoice.amount_due), Decimal("0.00"))).where(
                Invoice.status == InvoiceStatus.CONFIRMED.value,
                Invoice.issue_date <= curr,
            )
            outstanding = db.execute(out_stmt).scalar() or Decimal("0.00")

            # Overdue on date
            overdue_stmt = select(
                func.count(Invoice.id),
                func.coalesce(func.sum(Invoice.amount_due), Decimal("0.00")),
            ).where(
                Invoice.status == InvoiceStatus.CONFIRMED.value,
                Invoice.due_date < curr,
                Invoice.amount_due > 0,
            )
            o_row = db.execute(overdue_stmt).one()
            overdue_cnt = int(o_row[0])
            overdue_amt = o_row[1]

            # Upsert into daily_metrics
            existing = db.execute(
                select(DailyMetrics).where(DailyMetrics.date == curr)
            ).scalar_one_or_none()
            if not existing:
                metric = DailyMetrics(
                    date=curr,
                    active_subscriptions=active_cnt,
                    mrr=mrr_val,
                    billed=billed,
                    collected=collected,
                    outstanding=outstanding,
                    overdue_amount=overdue_amt,
                    overdue_count=overdue_cnt,
                )
                db.add(metric)
            else:
                existing.active_subscriptions = active_cnt
                existing.mrr = mrr_val
                existing.billed = billed
                existing.collected = collected
                existing.outstanding = outstanding
                existing.overdue_amount = overdue_amt
                existing.overdue_count = overdue_cnt

            db.flush()
            count += 1
            curr += timedelta(days=1)

        db.commit()
        if on_date is not None:
            return db.execute(select(DailyMetrics).where(DailyMetrics.date == on_date)).scalar_one()
        return count


dashboard_service = DashboardService()
