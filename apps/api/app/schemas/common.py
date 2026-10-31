from decimal import Decimal
from typing import Annotated

from pydantic import PlainSerializer

# Serializes Decimal to 2-decimal string (e.g. "560.00")
MoneyStr = Annotated[
    Decimal,
    PlainSerializer(lambda x: f"{x:.2f}" if x is not None else None, return_type=str),
]

# Serializes percentage to 2-decimal string (e.g. "18.00")
PercentStr = Annotated[
    Decimal,
    PlainSerializer(lambda x: f"{x:.2f}" if x is not None else None, return_type=str),
]
