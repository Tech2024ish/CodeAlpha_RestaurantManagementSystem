from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class LedgerEntry:
    """A future immutable stock movement contract."""

    quantity_delta: Decimal
    reason: str
