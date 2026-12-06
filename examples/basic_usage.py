from __future__ import annotations

import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

try:
    from quote_quality import OptionChain, OptionContract, validate_chain, validate_quote
    from quote_quality.gates import GateConfig
except ImportError:  # pragma: no cover - fallback when running without editable install
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
    from quote_quality import OptionChain, OptionContract, validate_chain, validate_quote
    from quote_quality.gates import GateConfig


def main() -> None:
    now = datetime(2026, 12, 6, 15, 0, 0, tzinfo=timezone.utc)
    cfg = GateConfig(now=now)

    verified = OptionContract(
        symbol="AAPL261218C00200000",
        underlying="AAPL",
        option_type="call",
        strike=200.0,
        expiry=date(2026, 12, 18),
        bid=5.40,
        ask=5.60,
        last=5.50,
        underlying_price=204.0,
        quote_time=now - timedelta(minutes=2),
    )

    stale = verified.model_copy(update={"quote_time": now - timedelta(minutes=20)})
    crossed = verified.model_copy(update={"bid": 6.00, "ask": 5.50})

    for label, contract in [("verified", verified), ("stale", stale), ("crossed", crossed)]:
        result = validate_quote(contract, cfg)
        print(f"[{label}] state={result.state.value}")
        for reason in result.reasons:
            print(f"  - {reason.code.value} (blocking={reason.blocking}): {reason.message}")

    dup_chain = OptionChain(contracts=[verified, verified.model_copy()])
    chain_result = validate_chain(dup_chain, cfg)
    print(f"[duplicate_chain] state={chain_result.state.value}")
    for reason in chain_result.reasons:
        print(f"  - {reason.code.value} (blocking={reason.blocking}): {reason.message}")


if __name__ == "__main__":
    main()
