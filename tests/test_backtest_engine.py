"""回测引擎测试"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

import pandas as pd
import numpy as np
import pytest

from core.backtest_engine import BacktestEngine
from core.strategy import BaseStrategy, Context
from core.portfolio import Portfolio
from core.metrics import compute_metrics


@pytest.fixture
def sample_data():
    """生成 60 个交易日的模拟行情"""
    np.random.seed(42)
    n = 60
    dates = pd.date_range("2024-01-02", periods=n, freq="B")
    close = 10 + np.cumsum(np.random.randn(n) * 0.2)
    close = np.maximum(close, 1)  # 确保价格为正
    return pd.DataFrame({
        "日期": dates,
        "开盘": close + np.random.randn(n) * 0.05,
        "收盘": close,
        "最高": close + abs(np.random.randn(n) * 0.1),
        "最低": close - abs(np.random.randn(n) * 0.1),
        "成交量": np.random.randint(10000, 100000, n),
    })


class BuyAndHoldStrategy(BaseStrategy):
    """简单买入持有策略"""

    @property
    def name(self):
        return "买入持有"

    def add_indicators(self, data):
        return data

    def on_bar(self, ctx):
        # 第一天全仓买入
        if ctx.bar_index == 0 and ctx.position_shares == 0:
            shares = int(ctx.cash * 0.9 / ctx.close / 100) * 100
            if shares >= 100:
                ctx.buy(shares, reason="初始买入")


class DoNothingStrategy(BaseStrategy):
    """不做任何操作的策略"""

    @property
    def name(self):
        return "空策略"

    def on_bar(self, ctx):
        pass


def test_portfolio_basic():
    """测试组合基本功能"""
    p = Portfolio(100000)
    assert p.cash == 100000
    assert p.positions == {}

    # 买入
    ok = p.buy("000001", 1000, 10.0, "2024-01-02")
    assert ok
    assert p.cash < 100000
    assert "000001" in p.positions
    assert p.positions["000001"]["shares"] == 1000


def test_portfolio_t_plus_1():
    """测试 T+1 规则"""
    p = Portfolio(100000)
    p.buy("000001", 1000, 10.0, "2024-01-02")

    # 同日卖出应失败
    ok = p.sell("000001", 1000, 10.5, "2024-01-02")
    assert not ok

    # 次日卖出应成功
    ok = p.sell("000001", 1000, 10.5, "2024-01-03")
    assert ok
    assert "000001" not in p.positions


def test_portfolio_lot_size():
    """测试手数限制"""
    p = Portfolio(100000)
    # 非 100 整数倍应失败
    ok = p.buy("000001", 150, 10.0, "2024-01-02")
    assert not ok
    # 100 整数倍应成功
    ok = p.buy("000001", 100, 10.0, "2024-01-02")
    assert ok


def test_portfolio_insufficient_funds():
    """测试资金不足"""
    p = Portfolio(1000)
    ok = p.buy("000001", 1000, 10.0, "2024-01-02")
    assert not ok


def test_backtest_engine_buy_and_hold(sample_data):
    """测试回测引擎 + 买入持有策略"""
    engine = BacktestEngine(initial_capital=100000)
    strategy = BuyAndHoldStrategy()
    result = engine.run(strategy, sample_data, code="000001")

    assert result.metrics is not None
    assert "总收益率" in result.metrics
    assert len(result.equity_curve) == len(sample_data)
    assert result.strategy_name == "买入持有"


def test_backtest_engine_do_nothing(sample_data):
    """测试空策略"""
    engine = BacktestEngine(initial_capital=100000)
    strategy = DoNothingStrategy()
    result = engine.run(strategy, sample_data, code="000001")

    # 空策略不交易，资金不变
    assert result.metrics["总交易次数"] == 0
    assert result.metrics["最终资金"] == 100000


def test_backtest_empty_data():
    """测试空数据"""
    engine = BacktestEngine()
    with pytest.raises(ValueError):
        engine.run(DoNothingStrategy(), pd.DataFrame())


def test_metrics_compute():
    """测试绩效指标计算"""
    equity = [
        {"date": "2024-01-02", "total_value": 100000, "cash": 50000, "position_value": 50000, "return_pct": 0},
        {"date": "2024-01-03", "total_value": 102000, "cash": 52000, "position_value": 50000, "return_pct": 2},
        {"date": "2024-01-04", "total_value": 101000, "cash": 51000, "position_value": 50000, "return_pct": -1},
        {"date": "2024-01-05", "total_value": 105000, "cash": 55000, "position_value": 50000, "return_pct": 4},
    ]
    trades = []
    m = compute_metrics(equity, trades)
    assert "总收益率" in m
    assert m["总收益率"] > 0
    assert m["总交易次数"] == 0
