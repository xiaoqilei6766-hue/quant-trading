"""绩效指标计算模块"""

import pandas as pd
import numpy as np

from config import RISK_FREE_RATE


def compute_metrics(equity_curve, trades, benchmark_prices=None):
    """
    计算回测绩效指标

    参数:
        equity_curve: list of dict，每日净值记录
            [{date, total_value, cash, position_value, return_pct}]
        trades: list of Trade，已完成交易
        benchmark_prices: 基准收盘价序列（可选）

    返回:
        dict，包含所有绩效指标
    """
    if not equity_curve:
        return {}

    values = pd.Series([e["total_value"] for e in equity_curve])
    initial = values.iloc[0]
    final = values.iloc[-1]

    # 日收益率
    daily_returns = values.pct_change().dropna()
    n_days = len(values)

    # ── 年化收益率 ──
    total_return = (final - initial) / initial
    years = n_days / 252
    annual_return = (1 + total_return) ** (1 / max(years, 0.01)) - 1 if years > 0 else 0

    # ── 最大回撤 ──
    cummax = values.cummax()
    drawdown = (values - cummax) / cummax
    max_drawdown = drawdown.min()

    # ── 夏普比率 ──
    excess = daily_returns - RISK_FREE_RATE / 252
    sharpe = (
        (excess.mean() / excess.std()) * np.sqrt(252)
        if excess.std() > 0
        else 0
    )

    # ── 索提诺比率 ──
    neg_returns = daily_returns[daily_returns < 0]
    sortino = (
        (excess.mean() / neg_returns.std()) * np.sqrt(252)
        if len(neg_returns) > 0 and neg_returns.std() > 0
        else 0
    )

    # ── 交易统计 ──
    n_trades = len(trades)
    if n_trades > 0:
        wins = [t for t in trades if t.pnl > 0]
        losses = [t for t in trades if t.pnl <= 0]
        win_rate = len(wins) / n_trades
        avg_win = np.mean([t.pnl for t in wins]) if wins else 0
        avg_loss = abs(np.mean([t.pnl for t in losses])) if losses else 0
        profit_loss_ratio = avg_win / avg_loss if avg_loss > 0 else float("inf")
    else:
        win_rate = 0
        avg_win = 0
        avg_loss = 0
        profit_loss_ratio = 0

    # ── 基准对比 ──
    benchmark_return = 0
    if benchmark_prices is not None and len(benchmark_prices) > 0:
        benchmark_return = (benchmark_prices.iloc[-1] - benchmark_prices.iloc[0]) / benchmark_prices.iloc[0]

    return {
        "初始资金": initial,
        "最终资金": round(final, 2),
        "总收益率": round(total_return * 100, 2),
        "年化收益率": round(annual_return * 100, 2),
        "最大回撤": round(max_drawdown * 100, 2),
        "夏普比率": round(sharpe, 3),
        "索提诺比率": round(sortino, 3),
        "总交易次数": n_trades,
        "胜率": round(win_rate * 100, 2),
        "平均盈利": round(avg_win, 2),
        "平均亏损": round(avg_loss, 2),
        "盈亏比": round(profit_loss_ratio, 2),
        "交易天数": n_days,
        "基准收益率": round(benchmark_return * 100, 2),
    }
