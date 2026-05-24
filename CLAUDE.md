# A 股量化交易平台

基于 Python + Streamlit + AkShare 的 A 股量化回测平台。

## 技术栈

- **Python**: 3.12+（通过 Homebrew 安装，系统自带 3.9 的 LibreSSL 过旧不可用）
- **数据源**: AkShare（新浪数据源为主，东方财富为备用）
- **前端**: Streamlit（多页面应用）
- **图表**: Plotly（交互式 K 线图、净值曲线）
- **指标**: ta 库（MA, MACD, RSI, 布林带, KDJ, ATR）
- **存储**: SQLite（数据缓存）

## 项目结构

```
quant-trading/
├── config.py               # 全局配置（交易参数、路径）
├── core/                   # 核心模块
│   ├── data_fetcher.py     # AkShare 数据获取（新浪为主）+ SQLite 缓存 + 批量获取
│   ├── indicators.py       # 技术指标封装（MA, MACD, RSI, BOLL, KDJ, ATR）
│   ├── strategy.py         # 策略基类 + Context
│   ├── portfolio.py        # 组合管理（T+1、手续费）
│   ├── backtest_engine.py  # 回测引擎
│   ├── metrics.py          # 绩效指标计算
│   ├── factor_model.py     # 多因子选股模型（PE + PB + ROE + 动量打分）
│   ├── signal_scanner.py   # 信号检测模块（全市场扫描）
│   ├── risk_manager.py     # 风控管理（仓位限制、涨跌停、日亏损）
│   ├── paper_trader.py     # 模拟交易引擎（JSON 持久化、自动交易）
│   └── broker_interface.py # 券商抽象接口 + PaperBroker 实现
├── strategies/             # 策略实现
│   ├── ma_crossover.py     # 均线交叉策略
│   ├── macd_strategy.py    # MACD 金叉/死叉策略
│   ├── rsi_strategy.py     # RSI 超买超卖策略
│   ├── bollinger_strategy.py # 布林带突破策略
│   └── multi_factor.py     # 多因子动量策略
├── app.py                  # Streamlit 主入口
├── pages/                  # Streamlit 子页面
│   ├── 1_market_overview.py  # 市场总览（指数行情、板块热力图）
│   ├── 2_backtest.py         # 回测系统（支持 5 个策略）
│   ├── 3_stock_analysis.py   # 个股分析（K线、技术指标、基本面）
│   ├── 4_stock_screener.py   # 选股器（基本面+技术面+多因子打分）
│   ├── 5_signal_scanner.py   # 信号扫描（全市场策略扫描+导出）
│   └── 6_paper_trading.py    # 模拟交易（持仓管理、手动/自动交易、权益曲线）
├── data/                   # 数据目录
│   ├── cache/              # SQLite 缓存（自动创建）
│   ├── results/            # 回测结果输出
│   └── paper_portfolio.json # 模拟盘状态（自动创建）
├── venv/                   # Python 3.12 虚拟环境
└── tests/                  # 测试
```

## 开发命令

```bash
# 首次安装（创建虚拟环境）
/opt/homebrew/bin/python3.12 -m venv venv
./venv/bin/pip install -r requirements.txt

# 启动应用
./venv/bin/streamlit run app.py

# 运行测试
./venv/bin/python3 -m pytest tests/ -v

# 清除数据缓存
rm -f data/cache/cache.db
```

## 添加新策略

1. 在 `strategies/` 下创建新文件（如 `macd_strategy.py`）
2. 继承 `BaseStrategy`，实现 `name`、`add_indicators`、`on_bar`
3. 在 `strategies/__init__.py` 中注册
4. 在 `pages/2_backtest.py` 的策略下拉菜单中添加

策略模板：
```python
from core.strategy import BaseStrategy

class MyStrategy(BaseStrategy):
    def __init__(self, param1=10):
        self.param1 = param1

    @property
    def name(self):
        return "我的策略"

    def add_indicators(self, data):
        return self.with_ma(data, (self.param1,))

    def on_bar(self, ctx):
        if ctx.position_shares == 0 and 买入条件:
            shares = int(ctx.cash * 0.9 / ctx.close / 100) * 100
            ctx.buy(shares, reason="买入原因")
        elif ctx.position_shares > 0 and 卖出条件:
            ctx.sell_all(reason="卖出原因")
```

## 数据源说明

- **主数据源**: 新浪财经（`stock_zh_a_daily`），更稳定
- **备用数据源**: 东方财富（`stock_zh_a_hist`），数据更丰富但部分网络环境下不稳定
- 数据获取后自动缓存到 SQLite，1 小时内重复请求走缓存
- 列名统一为中文：日期、开盘、收盘、最高、最低、成交量、成交额

## A 股交易规则（已内置）

- **T+1**: 当日买入的股票次日才能卖出
- **手数**: 买入必须是 100 股的整数倍
- **佣金**: 万三（最低 5 元）
- **印花税**: 千一（仅卖出）
- **滑点**: 默认 0.2%
