from __future__ import annotations

import json
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from quote_quality import (
    OptionChain,
    OptionContract,
    QualityState,
    ReasonCode,
    validate_chain,
    validate_quote,
)
from quote_quality.gates import GateConfig

FIXTURES_DIR = Path(__file__).parent / "fixtures"


def test_validate_quote_verified(valid_contract: OptionContract, default_config: GateConfig) -> None:
    res = validate_quote(valid_contract, default_config)
    assert res.state == QualityState.VERIFIED
    assert res.reasons == []
    assert res.contract is not None


def test_validate_quote_approximate_stale(
    valid_contract: OptionContract, default_config: GateConfig, fixed_now: datetime
) -> None:
    stale = valid_contract.model_copy(update={"quote_time": fixed_now - timedelta(minutes=20)})
    res = validate_quote(stale, default_config)
    assert res.state == QualityState.APPROXIMATE
    assert [r.code for r in res.reasons] == [ReasonCode.STALE_QUOTE]


def test_validate_quote_dict_and_missing_required(default_config: GateConfig) -> None:
    res = validate_quote({"symbol": "AAPL261218C00200000", "underlying": "AAPL"}, default_config)
    assert res.state == QualityState.BLOCKED
    assert res.contract is None
    assert [r.code for r in res.reasons] == [ReasonCode.MISSING_REQUIRED]


def test_validate_chain_empty(default_config: GateConfig) -> None:
    res = validate_chain([], default_config)
    assert res.state == QualityState.BLOCKED
    assert [r.code for r in res.reasons] == [ReasonCode.MISSING_REQUIRED]
    assert res.results == []


def test_validate_chain_worst_state_aggregation(
    valid_contract: OptionContract, default_config: GateConfig, fixed_now: datetime
) -> None:
    stale = valid_contract.model_copy(
        update={
            "symbol": "AAPL261218C00205000",
            "strike": 205.0,
            "quote_time": fixed_now - timedelta(minutes=20),
        }
    )
    res_approx = validate_chain(OptionChain(contracts=[valid_contract, stale]), default_config)
    assert res_approx.state == QualityState.APPROXIMATE

    crossed = valid_contract.model_copy(
        update={
            "symbol": "AAPL261218C00210000",
            "strike": 210.0,
            "bid": 6.0,
            "ask": 5.0,
        }
    )
    res_blocked = validate_chain(OptionChain(contracts=[valid_contract, stale, crossed]), default_config)
    assert res_blocked.state == QualityState.BLOCKED


@pytest.mark.parametrize(
    "fixture_name",
    [
        "verified_quote.json",
        "stale_quote.json",
        "crossed_market.json",
        "missing_bid_ask.json",
        "intrinsic_violation.json",
        "malformed_symbol.json",
        "missing_required.json",
        "duplicate_chain.json",
    ],
)
def test_json_fixtures(fixture_name: str) -> None:
    payload = json.loads((FIXTURES_DIR / fixture_name).read_text(encoding="utf-8"))
    cfg = GateConfig(now=datetime.fromisoformat(payload["as_of"]))
    expected_state = QualityState(payload["expected_state"])
    expected_codes = payload["expected_codes"]

    if "contract" in payload:
        res = validate_quote(payload["contract"], cfg)
        codes = [r.code.value for r in res.reasons]
    else:
        res = validate_chain(payload["chain"], cfg)
        codes = [r.code.value for r in res.reasons] + [
            r.code.value for item in res.results for r in item.reasons
        ]

    assert res.state == expected_state
    for code in expected_codes:
        assert code in codes
