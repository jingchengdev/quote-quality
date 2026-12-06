from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from quote_quality.gates import (
    GateConfig,
    check_bid_ask,
    check_duplicates,
    check_intrinsic,
    check_required_quote_fields,
    check_strike,
    check_symbol,
    check_timestamp,
)
from quote_quality.reasons import ReasonCode
from quote_quality.schema import OptionChain, OptionContract


def test_check_required_quote_fields_missing_all(valid_contract: OptionContract) -> None:
    c = valid_contract.model_copy(update={"bid": None, "ask": None, "last": None})
    reasons = check_required_quote_fields(c)
    assert len(reasons) == 1
    assert reasons[0].code == ReasonCode.MISSING_REQUIRED
    assert reasons[0].blocking is True


def test_check_symbol_valid_forms(valid_contract: OptionContract) -> None:
    assert check_symbol(valid_contract) == []
    assert check_symbol(valid_contract.model_copy(update={"symbol": "AAPL"})) == []
    assert check_symbol(valid_contract.model_copy(update={"symbol": "AAPL 261218C00200000"})) == []


def test_check_symbol_malformed(valid_contract: OptionContract) -> None:
    for bad in ("", "   ", "???", "AAPL*", "AAPL261218X00200000"):
        reasons = check_symbol(valid_contract.model_copy(update={"symbol": bad}))
        assert len(reasons) == 1
        assert reasons[0].code == ReasonCode.MALFORMED_SYMBOL
        assert reasons[0].blocking is True


def test_check_bid_ask_cases(valid_contract: OptionContract) -> None:
    # Locked market (bid == ask) is OK
    assert check_bid_ask(valid_contract.model_copy(update={"bid": 5.50, "ask": 5.50})) == []

    # Missing both
    r_both = check_bid_ask(valid_contract.model_copy(update={"bid": None, "ask": None}))
    assert [r.code for r in r_both] == [ReasonCode.MISSING_BID_ASK]
    assert r_both[0].blocking is True

    # Missing bid
    r_bid = check_bid_ask(valid_contract.model_copy(update={"bid": None}))
    assert [r.code for r in r_bid] == [ReasonCode.MISSING_BID]

    # Missing ask
    r_ask = check_bid_ask(valid_contract.model_copy(update={"ask": None}))
    assert [r.code for r in r_ask] == [ReasonCode.MISSING_ASK]

    # Crossed market
    r_crossed = check_bid_ask(valid_contract.model_copy(update={"bid": 6.0, "ask": 5.5}))
    assert [r.code for r in r_crossed] == [ReasonCode.CROSSED_MARKET]
    assert r_crossed[0].blocking is True


def test_check_timestamp_cases(valid_contract: OptionContract, default_config: GateConfig, fixed_now: datetime) -> None:
    # Fresh
    assert check_timestamp(valid_contract, default_config) == []

    # Missing timestamp -> non-blocking STALE_QUOTE
    r_missing = check_timestamp(valid_contract.model_copy(update={"quote_time": None}), default_config)
    assert [r.code for r in r_missing] == [ReasonCode.STALE_QUOTE]
    assert r_missing[0].blocking is False

    # Stale (> 15m, <= 60m) -> non-blocking STALE_QUOTE
    stale_time = fixed_now - timedelta(minutes=20)
    r_stale = check_timestamp(valid_contract.model_copy(update={"quote_time": stale_time}), default_config)
    assert [r.code for r in r_stale] == [ReasonCode.STALE_QUOTE]
    assert r_stale[0].blocking is False

    # Expired (> 60m) -> blocking QUOTE_EXPIRED
    expired_time = fixed_now - timedelta(minutes=65)
    r_exp = check_timestamp(valid_contract.model_copy(update={"quote_time": expired_time}), default_config)
    assert [r.code for r in r_exp] == [ReasonCode.QUOTE_EXPIRED]
    assert r_exp[0].blocking is True

    # Future (> 1m) -> non-blocking STALE_QUOTE
    future_time = fixed_now + timedelta(minutes=5)
    r_fut = check_timestamp(valid_contract.model_copy(update={"quote_time": future_time}), default_config)
    assert [r.code for r in r_fut] == [ReasonCode.STALE_QUOTE]
    assert r_fut[0].blocking is False
    assert "future" in r_fut[0].message.lower()


def test_check_intrinsic_call_and_put(valid_contract: OptionContract, default_config: GateConfig) -> None:
    # Skip when underlying_price is missing
    assert check_intrinsic(valid_contract.model_copy(update={"underlying_price": None}), default_config) == []

    # Call intrinsic = 205 - 200 = 5.0; mid = 4.80 -> deficit 0.20 (suspect)
    c_suspect = valid_contract.model_copy(update={"underlying_price": 205.0, "bid": 4.70, "ask": 4.90})
    r_suspect = check_intrinsic(c_suspect, default_config)
    assert [r.code for r in r_suspect] == [ReasonCode.INTRINSIC_SUSPECT]
    assert r_suspect[0].blocking is False

    # Call intrinsic = 5.0; mid = 4.00 -> deficit 1.00 (violation)
    c_viol = valid_contract.model_copy(update={"underlying_price": 205.0, "bid": 3.90, "ask": 4.10})
    r_viol = check_intrinsic(c_viol, default_config)
    assert [r.code for r in r_viol] == [ReasonCode.INTRINSIC_VIOLATION]
    assert r_viol[0].blocking is True

    # Put intrinsic = 210 - 200 = 10.0; mid = 9.00 -> deficit 1.00 (violation)
    p_viol = valid_contract.model_copy(
        update={
            "symbol": "AAPL261218P00210000",
            "option_type": "put",
            "strike": 210.0,
            "underlying_price": 200.0,
            "bid": 8.90,
            "ask": 9.10,
        }
    )
    r_put = check_intrinsic(p_viol, default_config)
    assert [r.code for r in r_put] == [ReasonCode.INTRINSIC_VIOLATION]


def test_check_duplicates(valid_contract: OptionContract) -> None:
    chain = OptionChain(contracts=[valid_contract, valid_contract.model_copy()])
    reasons = check_duplicates(chain)
    assert any(r.code == ReasonCode.DUPLICATE_CONTRACT and r.blocking for r in reasons)


def test_check_strike() -> None:
    bad = OptionContract.model_construct(
        symbol="AAPL261218C00200000",
        underlying="AAPL",
        option_type="call",
        strike=0.0,
        expiry=date(2026, 12, 18),
    )
    reasons = check_strike(bad)
    assert [r.code for r in reasons] == [ReasonCode.INVALID_STRIKE]
    assert reasons[0].blocking is True
