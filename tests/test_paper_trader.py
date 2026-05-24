"""模拟交易引擎测试"""

import sys
from pathlib import Path
from datetime import datetime, timedelta

sys.path.insert(0, str(Path(__file__).parent.parent))

from core.paper_trader import PaperTrader
from core.risk_manager import RiskConfig


def make_trader(tmp_path: Path, **risk_overrides) -> PaperTrader:
    """创建测试用 PaperTrader（使用临时文件）"""
    path = tmp_path / "test_portfolio.json"
    config = RiskConfig(**risk_overrides)
    return PaperTrader(risk_config=config, path=path)


def test_create_new(tmp_path):
    """新建模拟盘初始状态"""
    trader = make_trader(tmp_path)
    assert trader.portfolio.cash == 100000.0
    assert trader.portfolio.positions == {}
    assert trader.trade_log == []
    assert trader.equity_curve == []


def test_save_and_load(tmp_path):
    """状态保存和加载"""
    path = tmp_path / "test_portfolio.json"
    config = RiskConfig()

    # 创建并买入
    trader = PaperTrader(risk_config=config, path=path)
    trader.buy("000001", 100, 10.0, reason="测试", stock_name="测试股", _skip_time_check=True)

    # 重新加载
    trader2 = PaperTrader(risk_config=config, path=path)
    assert "000001" in trader2.portfolio.positions
    assert trader2.portfolio.positions["000001"]["shares"] == 100
    assert len(trader2.trade_log) == 1


def test_reset(tmp_path):
    """重置模拟盘"""
    trader = make_trader(tmp_path)
    trader.buy("000001", 100, 10.0, reason="测试", stock_name="测试股", _skip_time_check=True)
    assert len(trader.portfolio.positions) > 0

    trader.reset(50000)
    assert trader.portfolio.cash == 50000.0
    assert trader.portfolio.positions == {}
    assert trader.trade_log == []


def test_buy_success(tmp_path):
    """正常买入"""
    trader = make_trader(tmp_path)
    ok, msg = trader.buy("000001", 100, 10.0, stock_name="平安银行", _skip_time_check=True)
    assert ok is True
    assert "买入成功" in msg
    assert "000001" in trader.portfolio.positions
    assert trader.portfolio.positions["000001"]["shares"] == 100


def test_buy_insufficient_funds(tmp_path):
    """资金不足买入失败"""
    trader = make_trader(tmp_path, max_single_position_pct=0.99)
    ok, msg = trader.buy("000001", 10000, 100.0, stock_name="贵股", _skip_time_check=True)
    assert ok is False


def test_buy_lot_size(tmp_path):
    """非 100 股整数倍被拒绝（由 Portfolio 层检查）"""
    trader = make_trader(tmp_path)
    ok, msg = trader.buy("000001", 150, 10.0, stock_name="测试", _skip_time_check=True)
    assert ok is False


def test_buy_logs_trade(tmp_path):
    """买入记录到 trade_log"""
    trader = make_trader(tmp_path)
    trader.buy("000001", 100, 10.0, stock_name="平安银行", _skip_time_check=True)
    assert len(trader.trade_log) == 1
    assert trader.trade_log[0]["action"] == "买入"
    assert trader.trade_log[0]["result"] == "成功"


def test_buy_price_limit_up(tmp_path):
    """涨停时买入被风控拒绝"""
    trader = make_trader(tmp_path)
    ok, msg = trader.buy(
        "000001", 100, 11.0,
        prev_close=10.0,  # +10% 涨停
        stock_name="涨停股",
        _skip_time_check=True,
    )
    assert ok is False
    assert "风控" in msg
    assert len(trader.trade_log) == 1
    assert trader.trade_log[0]["result"] == "拒绝"


def test_sell_success(tmp_path):
    """正常卖出"""
    trader = make_trader(tmp_path)
    trader.buy("000001", 100, 10.0, stock_name="平安银行", _skip_time_check=True)

    # 修改 buy_date 以绕过 T+1
    yesterday = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
    trader.portfolio.positions["000001"]["buy_date"] = yesterday

    ok, msg = trader.sell("000001", 100, 11.0, stock_name="平安银行", _skip_time_check=True)
    assert ok is True
    assert "卖出成功" in msg
    assert "000001" not in trader.portfolio.positions


def test_sell_no_position(tmp_path):
    """无持仓卖出被拒绝"""
    trader = make_trader(tmp_path)
    ok, msg = trader.sell("000001", 100, 10.0, stock_name="测试", _skip_time_check=True)
    assert ok is False
    assert "风控" in msg


def test_get_summary_empty(tmp_path):
    """空盘摘要"""
    trader = make_trader(tmp_path)
    summary = trader.get_summary({})
    assert summary["总资金"] == 100000.0
    assert summary["现金"] == 100000.0
    assert summary["持仓市值"] == 0
    assert summary["持仓数"] == 0
    assert summary["总盈亏"] == 0


def test_get_summary_with_position(tmp_path):
    """有持仓的摘要"""
    trader = make_trader(tmp_path)
    trader.buy("000001", 1000, 10.0, stock_name="测试", _skip_time_check=True)

    prices = {"000001": 11.0}
    summary = trader.get_summary(prices)
    assert summary["持仓数"] == 1
    assert summary["持仓市值"] == 11000.0  # 1000 * 11
    assert summary["现金"] < 100000.0


def test_get_position_details(tmp_path):
    """持仓明细"""
    trader = make_trader(tmp_path)
    trader.buy("000001", 1000, 10.0, stock_name="测试", _skip_time_check=True)

    prices = {"000001": 12.0}
    details = trader.get_position_details(prices)
    assert len(details) == 1
    assert details[0]["代码"] == "000001"
    assert details[0]["持仓"] == 1000
    assert details[0]["现价"] == 12.0
    assert details[0]["盈亏"] > 0


def test_record_equity_snapshot(tmp_path):
    """权益快照记录"""
    trader = make_trader(tmp_path)
    trader._record_equity_snapshot({})
    assert len(trader.equity_curve) == 1
    assert trader.equity_curve[0]["total_value"] == 100000.0


def test_record_snapshot_same_day_update(tmp_path):
    """同一天多次刷新覆盖快照"""
    trader = make_trader(tmp_path)
    trader._record_equity_snapshot({})
    trader._record_equity_snapshot({})
    assert len(trader.equity_curve) == 1


def test_record_snapshot_different_day(tmp_path):
    """不同天追加快照"""
    trader = make_trader(tmp_path)
    trader._record_equity_snapshot({})
    # 手动修改上一条日期
    trader.equity_curve[0]["date"] = "2024-01-01"
    trader._record_equity_snapshot({})
    assert len(trader.equity_curve) == 2


if __name__ == "__main__":
    import tempfile

    tmp = Path(tempfile.mkdtemp())
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    passed = 0
    for t in tests:
        test_dir = tmp / t.__name__
        test_dir.mkdir(exist_ok=True)
        try:
            t(test_dir)
            print(f"  PASS  {t.__name__}")
            passed += 1
        except Exception as e:
            print(f"  FAIL  {t.__name__}: {e}")
    print(f"\n{passed}/{len(tests)} tests passed")
