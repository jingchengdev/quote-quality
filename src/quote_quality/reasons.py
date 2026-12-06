from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class QualityState(str, Enum):
    """Overall quality classification for a quote or option chain."""

    VERIFIED = "verified"
    APPROXIMATE = "approximate"
    BLOCKED = "blocked"


class ReasonCode(str, Enum):
    """Diagnostic reason codes emitted by schema validation and quality gates."""

    MISSING_REQUIRED = "MISSING_REQUIRED"
    MALFORMED_SYMBOL = "MALFORMED_SYMBOL"
    MISSING_BID = "MISSING_BID"
    MISSING_ASK = "MISSING_ASK"
    MISSING_BID_ASK = "MISSING_BID_ASK"
    CROSSED_MARKET = "CROSSED_MARKET"
    STALE_QUOTE = "STALE_QUOTE"
    QUOTE_EXPIRED = "QUOTE_EXPIRED"
    INTRINSIC_SUSPECT = "INTRINSIC_SUSPECT"
    INTRINSIC_VIOLATION = "INTRINSIC_VIOLATION"
    DUPLICATE_CONTRACT = "DUPLICATE_CONTRACT"
    INVALID_STRIKE = "INVALID_STRIKE"
    INVALID_PRICE = "INVALID_PRICE"


@dataclass(frozen=True, slots=True)
class Reason:
    """A single quality-gate or schema-validation diagnostic."""

    code: ReasonCode
    message: str
    blocking: bool
