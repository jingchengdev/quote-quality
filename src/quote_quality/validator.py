from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional

from pydantic import ValidationError

from quote_quality.gates import GateConfig, check_duplicates, run_quote_gates
from quote_quality.reasons import QualityState, Reason, ReasonCode
from quote_quality.schema import OptionChain, OptionContract


@dataclass(frozen=True, slots=True)
class QualityResult:
    """Validation and quality-gate result for a single option quote."""

    state: QualityState
    reasons: list[Reason]
    contract: Optional[OptionContract]


@dataclass(frozen=True, slots=True)
class ChainQualityResult:
    """Validation and quality-gate result for an option chain."""

    state: QualityState
    reasons: list[Reason]
    results: list[QualityResult]


def _decide_state(reasons: list[Reason]) -> QualityState:
    if any(r.blocking for r in reasons):
        return QualityState.BLOCKED
    if reasons:
        return QualityState.APPROXIMATE
    return QualityState.VERIFIED


def _worst_state(states: list[QualityState]) -> QualityState:
    if QualityState.BLOCKED in states:
        return QualityState.BLOCKED
    if QualityState.APPROXIMATE in states:
        return QualityState.APPROXIMATE
    return QualityState.VERIFIED


def validate_quote(
    data: OptionContract | dict[str, Any], config: Optional[GateConfig] = None
) -> QualityResult:
    """Validate a single quote (OptionContract or dict) against schema and quality gates."""
    cfg = config or GateConfig()

    if isinstance(data, OptionContract):
        contract = data
    else:
        try:
            contract = OptionContract.model_validate(data)
        except ValidationError as exc:
            return QualityResult(
                state=QualityState.BLOCKED,
                reasons=[
                    Reason(
                        code=ReasonCode.MISSING_REQUIRED,
                        message=f"Schema validation failed: {exc.errors()[0]['msg'] if exc.errors() else str(exc)}",
                        blocking=True,
                    )
                ],
                contract=None,
            )

    reasons = run_quote_gates(contract, cfg)
    return QualityResult(
        state=_decide_state(reasons),
        reasons=reasons,
        contract=contract,
    )


def validate_chain(
    data: OptionChain | dict[str, Any] | list[Any], config: Optional[GateConfig] = None
) -> ChainQualityResult:
    """Validate an option chain (OptionChain, dict, or list of contracts) against schema and quality gates."""
    cfg = config or GateConfig()

    if isinstance(data, OptionChain):
        chain = data
    elif isinstance(data, list):
        results = [validate_quote(item, cfg) for item in data]
        if not results:
            empty_reason = Reason(
                code=ReasonCode.MISSING_REQUIRED,
                message="chain contains no contracts",
                blocking=True,
            )
            return ChainQualityResult(
                state=QualityState.BLOCKED,
                reasons=[empty_reason],
                results=[],
            )
        valid_contracts = [r.contract for r in results if r.contract is not None]
        chain_reasons = check_duplicates(OptionChain(contracts=valid_contracts))
        all_states = [_decide_state(chain_reasons)] + [r.state for r in results]
        return ChainQualityResult(
            state=_worst_state(all_states),
            reasons=chain_reasons,
            results=results,
        )
    else:
        try:
            chain = OptionChain.model_validate(data)
        except ValidationError as exc:
            return ChainQualityResult(
                state=QualityState.BLOCKED,
                reasons=[
                    Reason(
                        code=ReasonCode.MISSING_REQUIRED,
                        message=f"Chain schema validation failed: {exc.errors()[0]['msg'] if exc.errors() else str(exc)}",
                        blocking=True,
                    )
                ],
                results=[],
            )

    if not chain.contracts:
        return ChainQualityResult(
            state=QualityState.BLOCKED,
            reasons=[
                Reason(
                    code=ReasonCode.MISSING_REQUIRED,
                    message="chain contains no contracts",
                    blocking=True,
                )
            ],
            results=[],
        )

    chain_reasons = check_duplicates(chain)
    results = [validate_quote(contract, cfg) for contract in chain.contracts]
    all_states = [_decide_state(chain_reasons)] + [r.state for r in results]
    return ChainQualityResult(
        state=_worst_state(all_states),
        reasons=chain_reasons,
        results=results,
    )
