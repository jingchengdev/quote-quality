# Quality Rules Specification

## Decision Rule

Every `validate_quote` and `validate_chain` call evaluates a list of `Reason(code, message, blocking)` diagnostics:

1. If any reason has `blocking=True`, the state is `blocked`.
2. Else if any reason is present, the state is `approximate`.
3. Else the state is `verified`.

For `validate_chain`, the chain state is the worst state across chain-level reasons and all contract results (`blocked > approximate > verified`).

## Gates and Thresholds

Default thresholds are defined in `GateConfig`:
- `stale_after`: `15 minutes`
- `expire_after`: `60 minutes`
- `intrinsic_suspect_tol`: `0.05`
- `intrinsic_violation_tol`: `0.50`
- `now`: `None` (defaults to current UTC time; injectable for deterministic tests)

### 1. Required Fields & Schema
- Missing required schema fields (`symbol`, `underlying`, `option_type`, `strike`, `expiry`) or invalid types emit `MISSING_REQUIRED` (`blocking=True`).
- If `bid`, `ask`, and `last` are all `None`, `check_required_quote_fields` emits `MISSING_REQUIRED` (`blocking=True`).
- Empty chains emit `MISSING_REQUIRED` (`blocking=True`).

### 2. Strike (`check_strike`)
- `strike <= 0` emits `INVALID_STRIKE` (`blocking=True`).

### 3. Symbol (`check_symbol`)
- Empty or whitespace-only symbols emit `MALFORMED_SYMBOL` (`blocking=True`).
- If `symbol` matches `underlying` (case-insensitive), it must match `^[A-Za-z0-9]{1,6}(?:\.[A-Za-z0-9]{1,2})?$`.
- Otherwise, `symbol` must match an OCC-like option symbol: `^[A-Za-z0-9]{1,6}\s?\d{6}[CPcp]\d{8}$`.

### 4. Bid / Ask (`check_bid_ask`)
- Negative `bid` or `ask`: `INVALID_PRICE` (`blocking=True`).
- Both `bid` and `ask` missing: `MISSING_BID_ASK` (`blocking=True`).
- `bid` missing: `MISSING_BID` (`blocking=True`).
- `ask` missing: `MISSING_ASK` (`blocking=True`).
- `bid > ask`: `CROSSED_MARKET` (`blocking=True`).
- `bid == ask` (locked market): allowed.

### 5. Timestamp (`check_timestamp`)
- `quote_time is None`: `STALE_QUOTE` (`blocking=False`).
- Naive `quote_time` is assumed UTC.
- `quote_time` more than 1 minute in the future: `STALE_QUOTE` (`blocking=False`).
- `age > expire_after`: `QUOTE_EXPIRED` (`blocking=True`).
- `age > stale_after`: `STALE_QUOTE` (`blocking=False`).

### 6. Intrinsic Value (`check_intrinsic`)
- Skipped if `underlying_price` is `None`, or if both `(bid, ask)` and `last` are missing.
- `mid = (bid + ask) / 2` when both `bid` and `ask` are present, else `last`.
- Call intrinsic: `max(0.0, spot - strike)`
- Put intrinsic: `max(0.0, strike - spot)`
- `deficit = intrinsic - mid`
- `deficit > intrinsic_violation_tol`: `INTRINSIC_VIOLATION` (`blocking=True`).
- `deficit > intrinsic_suspect_tol`: `INTRINSIC_SUSPECT` (`blocking=False`).

### 7. Duplicates (`check_duplicates`)
- Emits `DUPLICATE_CONTRACT` (`blocking=True`) if two contracts in a chain share:
  - `(underlying, option_type, strike, expiry)`, OR
  - non-empty `contract_id`, OR
  - normalized option `symbol`.

## Non-Goals

`quote-quality` does not price options, compute Greeks, give trade recommendations, or fetch market data.
