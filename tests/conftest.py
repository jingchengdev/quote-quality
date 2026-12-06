from __future__ import annotations

from datetime import date, datetime, timezone
import pytest

from quote_quality.gates import GateConfig
from quote_quality.schema import OptionContract

FIXED_NOW = datetime(2026, 12, 6, 15, 0, 0, tzinfo=timezone.utc)


@pytest.fixture
def fixed_now() -> datetime:
    return FIXED_NOW


@pytest.fixture
def default_config(fixed_now: datetime) -> GateConfig:
    return GateConfig(now=fixed_now)


@pytest.fixture
def valid_contract(fixed_now: datetime) -> OptionContract:
    return OptionContract(
        symbol="AAPL261218C00200000",
        underlying="AAPL",
        option_type="call",
        strike=200.0,
        expiry=date(2026, 12, 18),
        bid=5.40,
        ask=5.60,
        last=5.50,
        underlying_price=204.0,
        quote_time=fixed_now,
    )
