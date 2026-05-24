"""风控管理器测试"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from core.risk_manager import RiskManager, RiskConfig


def make_config(**overrides):
    """创建测试用风控配置"""
    defaults = {
        "max_single_position_pct": 0.20,
        "max_total_positions": 3,
        "daily_max_loss_pct": 0.05,
        "max_total_position_pct": 0.80,
        "price_limit": 0.10,
    }
    defaults.update(overrides)
    return RiskConfig(**defaults)


def make_rm(**overrides):
    return RiskManager(make_config(**overrides))


# ── 买入检查 ──


def test_normal_buy_passes():
    """正常小额买入应通过"""
    rm = make_rm()
    ok, msg = rm.check_buy(
        code="000001",
        price=10.0,
        shares=100,
        portfolio_value=100000,
        cash=50000,
        current_positions={},
    )
    assert ok is True
    assert msg == "通过"


def test_price_limit_up_blocks_buy():
    """涨停时应拒绝买入"""
    rm = make_rm()
    ok, msg = rm.check_buy(
        code="000001",
        price=11.0,  # +10% from 10
        shares=100,
        portfolio_value=100000,
        cash=50000,
        current_positions={},
        prev_close=10.0,
    )
    assert ok is False
    assert "涨停" in msg


def test_max_positions_blocks_buy():
    """持仓数达上限时拒绝新股票"""
    rm = make_rm(max_total_positions=3)
    positions = {
        "000001": {"shares": 100, "avg_cost": 10.0},
        "000002": {"shares": 100, "avg_cost": 20.0},
        "000003": {"shares": 100, "avg_cost": 15.0},
    }
    ok, msg = rm.check_buy(
        code="600000",
        price=10.0,
        shares=100,
        portfolio_value=100000,
        cash=50000,
        current_positions=positions,
    )
    assert ok is False
    assert "持仓数" in msg


def test_existing_position_not_counted_as_new():
    """加仓已有股票不受持仓数限制"""
    rm = make_rm(max_total_positions=3)
    positions = {
        "000001": {"shares": 100, "avg_cost": 10.0},
        "000002": {"shares": 100, "avg_cost": 20.0},
        "000003": {"shares": 100, "avg_cost": 15.0},
    }
    ok, msg = rm.check_buy(
        code="000001",  # 已持有，加仓
        price=10.0,
        shares=100,
        portfolio_value=100000,
        cash=50000,
        current_positions=positions,
    )
    # 加仓不受持仓数限制，但可能受单票仓位限制
    # 100*10 + 100*10 = 2000, 2000/100000 = 2%, 远低于 20%
    assert ok is True


def test_single_position_limit_blocks_buy():
    """单票仓位超限时拒绝"""
    rm = make_rm(max_single_position_pct=0.10)
    ok, msg = rm.check_buy(
        code="000001",
        price=10.0,
        shares=2000,  # 2000*10=20000, 20000/100000=20% > 10%
        portfolio_value=100000,
        cash=50000,
        current_positions={},
    )
    assert ok is False
    assert "单票仓位" in msg
    assert "最多可买" in msg


def test_total_position_limit_blocks_buy():
    """总仓位超限时拒绝"""
    rm = make_rm(max_total_position_pct=0.50, max_single_position_pct=0.50)
    positions = {
        "000001": {"shares": 2000, "avg_cost": 10.0},  # 已有 20000
    }
    ok, msg = rm.check_buy(
        code="000002",
        price=10.0,
        shares=4000,  # 新增 40000, 总计 60000/100000=60% > 50%
        portfolio_value=100000,
        cash=80000,
        current_positions=positions,
    )
    assert ok is False
    assert "总仓位" in msg


def test_insufficient_cash_blocks_buy():
    """现金不足时拒绝"""
    rm = make_rm(max_single_position_pct=0.50)
    ok, msg = rm.check_buy(
        code="000001",
        price=10.0,
        shares=4000,  # 4000*10=40000, 40000/100000=40% < 50% 单票通过
        portfolio_value=100000,
        cash=30000,  # 但现金只有 30000
        current_positions={},
    )
    assert ok is False
    assert "现金不足" in msg


def test_daily_loss_blocks_buy():
    """日亏损达上限时拒绝"""
    rm = make_rm(daily_max_loss_pct=0.05)
    ok, msg = rm.check_buy(
        code="000001",
        price=10.0,
        shares=100,
        portfolio_value=100000,
        cash=50000,
        current_positions={},
        today_pnl_pct=-0.06,
    )
    assert ok is False
    assert "日亏损" in msg


# ── 卖出检查 ──


def test_normal_sell_passes():
    """正常卖出应通过"""
    rm = make_rm()
    positions = {"000001": {"shares": 1000, "avg_cost": 10.0}}
    ok, msg = rm.check_sell(
        code="000001",
        price=11.0,
        shares=500,
        current_positions=positions,
    )
    assert ok is True
    assert msg == "通过"


def test_no_position_blocks_sell():
    """无持仓时拒绝卖出"""
    rm = make_rm()
    ok, msg = rm.check_sell(
        code="000001",
        price=10.0,
        shares=100,
        current_positions={},
    )
    assert ok is False
    assert "无持仓" in msg


def test_excess_shares_blocks_sell():
    """卖出股数超过持仓时拒绝"""
    rm = make_rm()
    positions = {"000001": {"shares": 500, "avg_cost": 10.0}}
    ok, msg = rm.check_sell(
        code="000001",
        price=10.0,
        shares=1000,
        current_positions=positions,
    )
    assert ok is False
    assert "股数错误" in msg


def test_price_limit_down_blocks_sell():
    """跌停时应拒绝卖出"""
    rm = make_rm()
    positions = {"000001": {"shares": 1000, "avg_cost": 10.0}}
    ok, msg = rm.check_sell(
        code="000001",
        price=9.0,  # -10% from 10
        shares=500,
        current_positions=positions,
        prev_close=10.0,
    )
    assert ok is False
    assert "跌停" in msg


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    passed = 0
    for t in tests:
        try:
            t()
            print(f"  PASS  {t.__name__}")
            passed += 1
        except Exception as e:
            print(f"  FAIL  {t.__name__}: {e}")
    print(f"\n{passed}/{len(tests)} tests passed")
