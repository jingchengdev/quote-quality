[English](README.md) | [繁體中文](README.zh-TW.md) | [简体中文](README.zh-CN.md)

# quote-quality

本翻译由 Grok Bot 协调 Antigravity CLI 完成。

一个轻巧、独立的 Python 库，用于对期权链报价执行质量门控与模式（schema）验证。

## 功能定位（做什么与不做什么）

`quote-quality` 仅会：
- 依据 Pydantic v2 模式（schema）验证输入数据
- 执行确定性质量门控检查
- 标记质量状态：`verified` | `approximate` | `blocked`
- 附加诊断原因代码和人类可读的消息

`quote-quality` **不会**：
- 为期权定价
- 计算希腊字母风险指标
- 提供交易建议
- 获取市场数据

## 安装

```bash
pip install -e ".[dev]"
```

## 5 分钟示例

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

可运行的完整脚本请参见 [examples/basic_usage.py](examples/basic_usage.py)。

## 质量规则摘要

判定规则：
- 任一 `blocking=True` 原因 -> `blocked`
- 任一 `blocking=False` 原因（且无阻断原因） -> `approximate`
- 无任何原因 -> `verified`

| 质量门控 | 原因代码 | 是否阻断 | 结果状态 |
| --- | --- | --- | --- |
| 模式（schema）／必填字段 | `MISSING_REQUIRED` | 是 | `blocked` |
| 行权价检查 | `INVALID_STRIKE` | 是 | `blocked` |
| 代码检查 | `MALFORMED_SYMBOL` | 是 | `blocked` |
| 买卖报价检查 | `MISSING_BID_ASK`, `MISSING_BID`, `MISSING_ASK`, `CROSSED_MARKET`, `INVALID_PRICE` | 是 | `blocked` |
| 时间戳检查 | `STALE_QUOTE`（>15m、缺失或未来时间 >1m） | 否 | `approximate` |
| 时间戳检查 | `QUOTE_EXPIRED`（>60m） | 是 | `blocked` |
| 内在价值检查 | `INTRINSIC_SUSPECT`（缺口 > $0.05） | 否 | `approximate` |
| 内在价值检查 | `INTRINSIC_VIOLATION`（缺口 > $0.50） | 是 | `blocked` |
| 重复合约检查 | `DUPLICATE_CONTRACT` | 是 | `blocked` |

完整细节请参见 [docs/quality-rules.md](docs/quality-rules.md)。

## 局限性

- 当缺少 `underlying_price`，或同时缺少 `bid`/`ask` 与 `last` 时，会跳过内在价值检查。
- 代码验证仅检查类似 OCC 和标的代码的结构模式，并不会验证实时交易所挂牌状态。

## 本项目如何构建

本项目由 Grok Bot（xAI 的智能体）负责规划、编排和验证。Grok Bot 驱动 Antigravity CLI（Gemini）来生成代码，Grok 本身并未编写代码。

工作流程如下：

1. 搭建库、测试和文档的脚手架
2. 将初始项目推送至此公开 GitHub 仓库
3. 两次独立的修复提交：SPDX 许可证表达式（`536a7b6`）以及从包根目录导出 `GateConfig`（`2f03622`）
4. 运行测试套件（21 项测试全部通过）

## 路线图

- 通过 Grok API（`api.x.ai`）提供可选的解释工具，将门控原因代码转换为通俗易懂的自然语言和繁体中文解释
- 继续使用 Grok Build 进行开发
- 扩展更多测试样例和模式（schema）

## 许可证

MIT — 参见 [LICENSE](LICENSE)。
