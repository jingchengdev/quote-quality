from __future__ import annotations

from datetime import date, datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

OptionType = Literal["call", "put"]


class OptionContract(BaseModel):
    """Structural schema for a single option-chain quote."""

    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    symbol: str = Field(..., description="Option symbol (OCC-like) or underlying ticker.")
    underlying: str = Field(..., description="Underlying ticker symbol, e.g. 'AAPL'.")
    option_type: OptionType = Field(..., description="Option right: 'call' or 'put'.")
    strike: float = Field(..., gt=0, description="Option strike price (must be > 0).")
    expiry: date = Field(..., description="Option expiration date.")
    bid: Optional[float] = Field(default=None, ge=0, description="Bid price (>= 0 when present).")
    ask: Optional[float] = Field(default=None, ge=0, description="Ask price (>= 0 when present).")
    last: Optional[float] = Field(default=None, ge=0, description="Last trade price (>= 0 when present).")
    underlying_price: Optional[float] = Field(
        default=None, gt=0, description="Spot price of the underlying (> 0 when present)."
    )
    quote_time: Optional[datetime] = Field(
        default=None, description="Quote timestamp (timezone-aware UTC preferred)."
    )
    contract_id: Optional[str] = Field(default=None, description="Optional unique contract identifier.")


Quote = OptionContract


class OptionChain(BaseModel):
    """Structural schema for a collection of option-chain quotes."""

    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    as_of: Optional[datetime] = Field(default=None, description="Chain snapshot timestamp.")
    underlying: Optional[str] = Field(default=None, description="Optional chain-level underlying ticker.")
    underlying_price: Optional[float] = Field(
        default=None, gt=0, description="Optional chain-level underlying spot price (> 0 when present)."
    )
    contracts: list[OptionContract] = Field(default_factory=list, description="List of option contracts.")
