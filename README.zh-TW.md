[English](README.md) | [繁體中文](README.zh-TW.md) | [简体中文](README.zh-CN.md)

# quote-quality

本翻譯由 Grok Bot 協調 Antigravity CLI 完成。

一個輕巧、獨立的 Python 函式庫，專門對選擇權鏈報價執行品質閘道與結構描述驗證。

## 功能定位（做什麼與不做什麼）

`quote-quality` 僅會：
- 依據 Pydantic v2 結構描述驗證輸入資料
- 執行確定性品質閘道檢查
- 標記品質狀態：`verified` | `approximate` | `blocked`
- 附加診斷原因代碼與人類可讀的訊息

`quote-quality` **不會**：
- 為選擇權定價
- 計算希臘字母風險值
- 提供交易建議
- 擷取市場資料

## 安裝

```bash
pip install -e ".[dev]"
```

## 5 分鐘範例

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

可執行的完整腳本請參閱 [examples/basic_usage.py](examples/basic_usage.py)。

## 品質規則摘要

判定規則：
- 任一 `blocking=True` 原因 -> `blocked`
- 任一 `blocking=False` 原因（且無阻斷原因） -> `approximate`
- 無任何原因 -> `verified`

| 品質閘道 | 原因代碼 | 是否阻斷 | 結果狀態 |
| --- | --- | --- | --- |
| 結構描述／必填欄位 | `MISSING_REQUIRED` | 是 | `blocked` |
| 履約價檢查 | `INVALID_STRIKE` | 是 | `blocked` |
| 代號檢查 | `MALFORMED_SYMBOL` | 是 | `blocked` |
| 買賣報價檢查 | `MISSING_BID_ASK`, `MISSING_BID`, `MISSING_ASK`, `CROSSED_MARKET`, `INVALID_PRICE` | 是 | `blocked` |
| 時間戳記檢查 | `STALE_QUOTE`（>15m、缺少，或未來時間 >1m） | 否 | `approximate` |
| 時間戳記檢查 | `QUOTE_EXPIRED`（>60m） | 是 | `blocked` |
| 內含價值檢查 | `INTRINSIC_SUSPECT`（缺口 > $0.05） | 否 | `approximate` |
| 內含價值檢查 | `INTRINSIC_VIOLATION`（缺口 > $0.50） | 是 | `blocked` |
| 重複合約檢查 | `DUPLICATE_CONTRACT` | 是 | `blocked` |

完整細節請參閱 [docs/quality-rules.md](docs/quality-rules.md)。

## 限制

- 當缺少 `underlying_price`，或同時缺少 `bid`/`ask` 與 `last` 時，會略過內含價值檢查。
- 代號驗證僅檢查類似 OCC 與標的代號的結構模式，並不會驗證即時交易所掛牌狀態。

## 本專案如何建置

本專案由 Grok Bot（xAI 的代理）負責規劃、編排與驗證。Grok Bot 驅動 Antigravity CLI（Gemini）來產生程式碼，Grok 本身並未直接撰寫程式碼。

開發流程如下：

1. 建立函式庫、測試與文件的骨架
2. 將初始專案推送至此公開 GitHub 儲存庫
3. 進行兩筆獨立的修正提交：SPDX 授權運算式（`536a7b6`）以及從套件根目錄匯出 `GateConfig`（`2f03622`）
4. 執行測試套件（21 項測試全部通過）

## 發展藍圖

- 透過 Grok API（`api.x.ai`）提供選用的說明工具，將品質閘道原因代碼轉換為淺顯易懂的白話與繁體中文說明
- 持續使用 Grok Build 進行開發
- 擴充更多測試範本與結構描述

## 授權

MIT — 詳見 [LICENSE](LICENSE)。
