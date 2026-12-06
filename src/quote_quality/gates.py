from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Optional

from quote_quality.reasons import Reason, ReasonCode
from quote_quality.schema import OptionChain, OptionContract

_UNDERLYING_RE = re.compile(r"^[A-Za-z0-9]{1,6}(?:\.[A-Za-z0-9]{1,2})?$")
_OCC_RE = re.compile(r"^[A-Za-z0-9]{1,6}\s?\d{6}[CPcp]\d{8}$")


@dataclass(frozen=True, slots=True)
class GateConfig:
    """Configuration thresholds and clock injection for quality gates."""

    stale_after: timedelta = timedelta(minutes=15)
    expire_after: timedelta = timedelta(minutes=60)
    intrinsic_suspect_tol: float = 0.05
    intrinsic_violation_tol: float = 0.50
    now: Optional[datetime] = None

    def resolved_now(self) -> datetime:
        """Return the configured UTC-aware reference time."""
        if self.now is None:
            return datetime.now(timezone.utc)
        if self.now.tzinfo is None:
            return self.now.replace(tzinfo=timezone.utc)
        return self.now.astimezone(timezone.utc)


def check_required_quote_fields(contract: OptionContract) -> list[Reason]:
    """Ensure at least one price field (bid, ask, or last) is present."""
    if contract.bid is None and contract.ask is None and contract.last is None:
        return [
            Reason(
                code=ReasonCode.MISSING_REQUIRED,
                message="Quote must include at least one of bid, ask, or last.",
                blocking=True,
            )
        ]
    return []


def check_symbol(contract: OptionContract) -> list[Reason]:
    """Validate that symbol is either the underlying ticker or a valid OCC-like option symbol."""
    symbol = contract.symbol.strip()
    if not symbol:
        return [
            Reason(
                code=ReasonCode.MALFORMED_SYMBOL,
                message="Symbol is empty or whitespace-only.",
                blocking=True,
            )
        ]

    underlying = contract.underlying.strip()
    if underlying and symbol.casefold() == underlying.casefold():
        if _UNDERLYING_RE.match(symbol):
            return []
        return [
            Reason(
                code=ReasonCode.MALFORMED_SYMBOL,
                message=f"Malformed underlying symbol: {symbol!r}.",
                blocking=True,
            )
        ]

    if _OCC_RE.match(symbol):
        return []

    return [
        Reason(
            code=ReasonCode.MALFORMED_SYMBOL,
            message=f"Malformed option symbol: {symbol!r}.",
            blocking=True,
        )
    ]


def check_bid_ask(contract: OptionContract) -> list[Reason]:
    """Validate bid/ask presence, non-negativity, and crossed-market conditions."""
    reasons: list[Reason] = []
    bid = contract.bid
    ask = contract.ask

    if bid is not None and bid < 0:
        reasons.append(
            Reason(
                code=ReasonCode.INVALID_PRICE,
                message=f"Bid price must be non-negative, got {bid}.",
                blocking=True,
            )
        )
    if ask is not None and ask < 0:
        reasons.append(
            Reason(
                code=ReasonCode.INVALID_PRICE,
                message=f"Ask price must be non-negative, got {ask}.",
                blocking=True,
            )
        )

    if bid is None and ask is None:
        reasons.append(
            Reason(
                code=ReasonCode.MISSING_BID_ASK,
                message="Both bid and ask are missing.",
                blocking=True,
            )
        )
    elif bid is None:
        reasons.append(
            Reason(
                code=ReasonCode.MISSING_BID,
                message="Bid price is missing.",
                blocking=True,
            )
        )
    elif ask is None:
        reasons.append(
            Reason(
                code=ReasonCode.MISSING_ASK,
                message="Ask price is missing.",
                blocking=True,
            )
        )
    elif bid > ask:
        reasons.append(
            Reason(
                code=ReasonCode.CROSSED_MARKET,
                message=f"Crossed market: bid ({bid}) > ask ({ask}).",
                blocking=True,
            )
        )

    return reasons


def check_timestamp(contract: OptionContract, config: GateConfig) -> list[Reason]:
    """Validate quote_time presence, staleness, expiration, and future skew."""
    if contract.quote_time is None:
        return [
            Reason(
                code=ReasonCode.STALE_QUOTE,
                message="Quote timestamp is missing; treating quote as unverified.",
                blocking=False,
            )
        ]

    quote_time = contract.quote_time
    if quote_time.tzinfo is None:
        quote_time = quote_time.replace(tzinfo=timezone.utc)
    else:
        quote_time = quote_time.astimezone(timezone.utc)

    now = config.resolved_now()
    age = now - quote_time

    if age < -timedelta(minutes=1):
        return [
            Reason(
                code=ReasonCode.STALE_QUOTE,
                message=f"Quote timestamp ({quote_time.isoformat()}) is in the future relative to {now.isoformat()}.",
                blocking=False,
            )
        ]

    if age > config.expire_after:
        return [
            Reason(
                code=ReasonCode.QUOTE_EXPIRED,
                message=f"Quote is expired (age {age} > {config.expire_after}).",
                blocking=True,
            )
        ]

    if age > config.stale_after:
        return [
            Reason(
                code=ReasonCode.STALE_QUOTE,
                message=f"Quote is stale (age {age} > {config.stale_after}).",
                blocking=False,
            )
        ]

    return []


def check_intrinsic(contract: OptionContract, config: GateConfig) -> list[Reason]:
    """Check whether the quote mid/last violates intrinsic value bounds."""
    spot = contract.underlying_price
    if spot is None or contract.strike is None or contract.option_type is None:
        return []

    if contract.bid is not None and contract.ask is not None:
        mid = (contract.bid + contract.ask) / 2.0
    elif contract.last is not None:
        mid = contract.last
    else:
        return []

    if contract.option_type == "call":
        intrinsic = max(0.0, spot - contract.strike)
    else:
        intrinsic = max(0.0, contract.strike - spot)

    deficit = intrinsic - mid
    if deficit > config.intrinsic_violation_tol:
        return [
            Reason(
                code=ReasonCode.INTRINSIC_VIOLATION,
                message=(
                    f"Quote price ({mid:.4f}) is {deficit:.4f} below intrinsic value "
                    f"({intrinsic:.4f}), exceeding tolerance ({config.intrinsic_violation_tol:.4f})."
                ),
                blocking=True,
            )
        ]
    if deficit > config.intrinsic_suspect_tol:
        return [
            Reason(
                code=ReasonCode.INTRINSIC_SUSPECT,
                message=(
                    f"Quote price ({mid:.4f}) is {deficit:.4f} below intrinsic value "
                    f"({intrinsic:.4f}), exceeding suspect tolerance ({config.intrinsic_suspect_tol:.4f})."
                ),
                blocking=False,
            )
        ]
    return []


def check_strike(contract: OptionContract) -> list[Reason]:
    """Validate that strike price is strictly positive."""
    if contract.strike <= 0:
        return [
            Reason(
                code=ReasonCode.INVALID_STRIKE,
                message=f"Strike must be > 0, got {contract.strike}.",
                blocking=True,
            )
        ]
    return []


def _normalized_symbol(symbol: str) -> str:
    return re.sub(r"\s+", "", symbol.strip()).upper()


def check_duplicates(chain: OptionChain) -> list[Reason]:
    """Detect duplicate contracts by (underlying, option_type, strike, expiry), contract_id, or symbol."""
    reasons: list[Reason] = []
    seen_tuples: dict[tuple[str, str, float, str], int] = {}
    seen_ids: dict[str, int] = {}
    seen_symbols: dict[str, int] = {}

    for idx, contract in enumerate(chain.contracts):
        key = (
            contract.underlying.strip().upper(),
            contract.option_type,
            float(contract.strike),
            contract.expiry.isoformat(),
        )
        if key in seen_tuples:
            reasons.append(
                Reason(
                    code=ReasonCode.DUPLICATE_CONTRACT,
                    message=(
                        f"Duplicate contract at index {idx} (matches index {seen_tuples[key]}) "
                        f"for key {key}."
                    ),
                    blocking=True,
                )
            )
        else:
            seen_tuples[key] = idx

        if contract.contract_id:
            cid = contract.contract_id.strip()
            if cid:
                if cid in seen_ids:
                    reasons.append(
                        Reason(
                            code=ReasonCode.DUPLICATE_CONTRACT,
                            message=(
                                f"Duplicate contract_id {cid!r} at index {idx} "
                                f"(matches index {seen_ids[cid]})."
                            ),
                            blocking=True,
                        )
                    )
                else:
                    seen_ids[cid] = idx

        norm_sym = _normalized_symbol(contract.symbol)
        if norm_sym and norm_sym != contract.underlying.strip().upper():
            if norm_sym in seen_symbols:
                reasons.append(
                    Reason(
                        code=ReasonCode.DUPLICATE_CONTRACT,
                        message=(
                            f"Duplicate option symbol {norm_sym!r} at index {idx} "
                            f"(matches index {seen_symbols[norm_sym]})."
                        ),
                        blocking=True,
                    )
                )
            else:
                seen_symbols[norm_sym] = idx

    return reasons


def run_quote_gates(contract: OptionContract, config: Optional[GateConfig] = None) -> list[Reason]:
    """Run all contract-level quality gates and return accumulated reasons."""
    cfg = config or GateConfig()
    reasons: list[Reason] = []
    reasons.extend(check_required_quote_fields(contract))
    reasons.extend(check_strike(contract))
    reasons.extend(check_symbol(contract))
    reasons.extend(check_bid_ask(contract))
    reasons.extend(check_timestamp(contract, cfg))
    reasons.extend(check_intrinsic(contract, cfg))
    return reasons


def run_chain_gates(
    chain: OptionChain, config: Optional[GateConfig] = None
) -> tuple[list[Reason], list[list[Reason]]]:
    """Run chain-level gates and per-contract gates."""
    cfg = config or GateConfig()
    chain_reasons = check_duplicates(chain)
    per_contract_reasons = [run_quote_gates(contract, cfg) for contract in chain.contracts]
    return chain_reasons, per_contract_reasons
