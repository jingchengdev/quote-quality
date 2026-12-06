[English](README.md) | [繁體中文](README.zh-TW.md) | [简体中文](README.zh-CN.md)

# quote-quality

A tiny, standalone Python library that performs quality gates and schema validation on option-chain quotes.

## What It Is (and Is Not)

`quote-quality` only:
- validates input against a Pydantic v2 schema
- runs deterministic quality gates
- labels a quality state: `verified` | `approximate` | `blocked`
- attaches diagnostic reason codes and human-readable messages

`quote-quality` does **not**:
- price options
- compute Greeks
- give trade recommendations
- fetch market data

## Installation

```bash
pip install -e ".[dev]"
```

## 5-Minute Example

```python
from datetime import date, datetime, timedelta, timezone
from quote_quality import OptionChain, OptionContract, validate_chain, validate_quote
from quote_quality.gates import GateConfig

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

result = validate_quote(verified, cfg)
print(result.state.value)  # "verified"
```

See [examples/basic_usage.py](examples/basic_usage.py) for a runnable script.

## Quality Rules Summary

Decision rule:
- Any `blocking=True` reason -> `blocked`
- Any `blocking=False` reason (and no blocking reasons) -> `approximate`
- No reasons -> `verified`

| Gate | Reason Code(s) | Blocking | Resulting State |
| --- | --- | --- | --- |
| Schema / required fields | `MISSING_REQUIRED` | Yes | `blocked` |
| Strike check | `INVALID_STRIKE` | Yes | `blocked` |
| Symbol check | `MALFORMED_SYMBOL` | Yes | `blocked` |
| Bid/ask check | `MISSING_BID_ASK`, `MISSING_BID`, `MISSING_ASK`, `CROSSED_MARKET`, `INVALID_PRICE` | Yes | `blocked` |
| Timestamp check | `STALE_QUOTE` (>15m, missing, or >1m future) | No | `approximate` |
| Timestamp check | `QUOTE_EXPIRED` (>60m) | Yes | `blocked` |
| Intrinsic check | `INTRINSIC_SUSPECT` (deficit > $0.05) | No | `approximate` |
| Intrinsic check | `INTRINSIC_VIOLATION` (deficit > $0.50) | Yes | `blocked` |
| Duplicate check | `DUPLICATE_CONTRACT` | Yes | `blocked` |

See [docs/quality-rules.md](docs/quality-rules.md) for full details.

## Limitations

- Intrinsic checks are skipped when `underlying_price` or both `bid`/`ask` and `last` are missing.
- Symbol validation checks structural OCC-like and ticker patterns; it does not verify live exchange listings.

## How this was built

This project was planned, orchestrated, and verified by Grok Bot (xAI's agent). Grok Bot drove Antigravity CLI (Gemini) to generate the code. Grok did not write the code itself.

The workflow was:

1. Scaffold the library, tests, and docs
2. Push the initial project to this public GitHub repository
3. Two separate fix commits: SPDX license expression (`536a7b6`) and exporting `GateConfig` from the package root (`2f03622`)
4. Run the test suite (21 tests passing)

## Roadmap

- An optional explainer, via the Grok API (`api.x.ai`), that turns gate reason codes into plain-language and Traditional Chinese explanations
- Continue development with Grok Build
- More fixtures and schemas

## License

MIT — see [LICENSE](LICENSE).
