"""
Universal keyset pagination helper for Brightloop API.

Provides:
- Base64 URL-safe opaque cursor encoding and decoding.
- Cursor format: JSON array [sort_value, id_str].
- Validation and tamper protection (raises ValidationError / 400).
- Support for Ascending / Descending keyset queries on SQLAlchemy queries.
"""

import base64
import json
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from sqlalchemy import Select, asc, desc

from app.core.errors import InvalidCursorError


@dataclass
class KeysetParams:
    limit: int = 25
    cursor: str | None = None
    sort_by: str = "created_at"
    sort_desc: bool = True

    MAX_LIMIT: int = 100
    DEFAULT_LIMIT: int = 25

    @classmethod
    def create(
        cls,
        limit: int = 25,
        cursor: str | None = None,
        sort_by: str = "created_at",
        sort_desc: bool = True,
    ) -> "KeysetParams":
        clamped_limit = max(1, min(limit, cls.MAX_LIMIT))
        return cls(
            limit=clamped_limit,
            cursor=cursor.strip() if cursor else None,
            sort_by=sort_by,
            sort_desc=sort_desc,
        )


@dataclass
class KeysetPage[T]:
    items: list[T]
    next_cursor: str | None
    has_more: bool


KeysetResponse = KeysetPage


def paginate_query(
    session: Any,
    query: Any,
    model: Any,
    params: KeysetParams,
    default_sort_field: str = "created_at",
    default_sort_direction: str = "desc",
) -> KeysetPage[Any]:
    _ = default_sort_direction
    sort_column = getattr(model, params.sort_by, None) or getattr(model, default_sort_field)
    paginated_query = apply_keyset_pagination(
        query=query,
        model=model,
        sort_column=sort_column,
        params=params,
    )
    results = list(session.execute(paginated_query).unique().scalars().all())
    has_more = len(results) > params.limit
    items = results[: params.limit]

    next_cursor = None
    if has_more and items:
        last_item = items[-1]
        last_val = getattr(last_item, sort_column.key)
        next_cursor = encode_cursor(last_val, last_item.id)

    return KeysetPage(items=items, next_cursor=next_cursor, has_more=has_more)


def get_keyset_params(
    limit: int = 25,
    cursor: str | None = None,
    sort_by: str = "created_at",
    sort_desc: bool = True,
) -> KeysetParams:
    return KeysetParams.create(
        limit=limit,
        cursor=cursor,
        sort_by=sort_by,
        sort_desc=sort_desc,
    )


def encode_cursor(sort_value: Any, item_id: UUID | str) -> str:
    """Encodes a sort value and entity ID into an opaque URL-safe string."""
    # Ensure serializable types (e.g. UUID, datetime, Decimal)
    serializable_val = sort_value
    if hasattr(sort_value, "isoformat"):
        serializable_val = sort_value.isoformat()
    elif hasattr(sort_value, "__str__") and not isinstance(sort_value, (int, float, str, bool)):
        serializable_val = str(sort_value)

    payload = [serializable_val, str(item_id)]
    dumped = json.dumps(payload, separators=(",", ":"))
    return base64.urlsafe_b64encode(dumped.encode("utf-8")).decode("utf-8")


def decode_cursor(cursor_str: str) -> tuple[Any, str]:
    """
    Decodes an opaque cursor string into (sort_value, item_id).
    Raises InvalidCursorError if the cursor is malformed, corrupted, or tampered with (HTTP 400).
    """
    try:
        raw_bytes = base64.urlsafe_b64decode(cursor_str.encode("utf-8"))
        payload = json.loads(raw_bytes.decode("utf-8"))
        if not isinstance(payload, list) or len(payload) != 2:
            raise ValueError("Cursor must be a 2-element array")
        return payload[0], payload[1]
    except Exception as exc:
        raise InvalidCursorError(
            message="Invalid or tampered pagination cursor.",
            details={"cursor": cursor_str, "error": str(exc)},
        ) from exc


def apply_keyset_pagination(
    query: Select,
    model: Any,
    sort_column: Any,
    params: KeysetParams,
    id_column: Any | None = None,
) -> Select:
    """
    Applies keyset pagination filter and ordering to an existing SQLAlchemy Select statement.
    Order is either:
      - DESC: (sort_column < cursor_sort_val) OR (sort_column == cursor_sort_val AND id < cursor_id)
      - ASC:  (sort_column > cursor_sort_val) OR (sort_column == cursor_sort_val AND id > cursor_id)
    """
    if id_column is None:
        id_column = model.id

    if params.cursor:
        sort_val, id_val = decode_cursor(params.cursor)
        # Handle string UUIDs
        try:
            parsed_id = UUID(id_val)
        except ValueError:
            parsed_id = id_val

        # Type conversion for ISO timestamp string to datetime
        import datetime

        from app.core.security import ensure_utc

        if isinstance(sort_val, str) and hasattr(sort_column.type, "python_type"):
            try:
                target_type = sort_column.type.python_type
                if issubclass(target_type, datetime.datetime):
                    dt = datetime.datetime.fromisoformat(sort_val)
                    sort_val = ensure_utc(dt)
                elif issubclass(target_type, datetime.date):
                    sort_val = datetime.date.fromisoformat(sort_val)
            except Exception:
                pass

        if params.sort_desc:
            query = query.where(
                (sort_column < sort_val) | ((sort_column == sort_val) & (id_column < parsed_id))
            )
        else:
            query = query.where(
                (sort_column > sort_val) | ((sort_column == sort_val) & (id_column > parsed_id))
            )

    # Order by sort_column, then by id_column for stable deterministic ordering
    if params.sort_desc:
        query = query.order_by(desc(sort_column), desc(id_column))
    else:
        query = query.order_by(asc(sort_column), asc(id_column))

    # Fetch limit + 1 to reliably determine if there is a next page
    return query.limit(params.limit + 1)
