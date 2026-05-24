"""组合管理模块

跟踪现金和持仓，处理 A 股交易规则（T+1、手数、手续费）。
"""

from __future__ import annotations

from config import (
    COMMISSION_RATE,
    MIN_COMMISSION,
    STAMP_TAX_RATE,
    SLIPPAGE,
    LOT_SIZE,
)


class Portfolio:
    """投资组合"""

    def __init__(self, initial_capital: float):
        self.initial_capital = initial_capital
        self.cash = initial_capital
        self.positions = {}   # code -> {shares, avg_cost, buy_date}
        self.trades = []      # 已完成的交易记录

    # ── 买入 ──

    def buy(self, code: str, shares: int, price: float, date: str, reason: str = "") -> bool:
        """
        买入股票

        规则:
            - 股数必须是 100 的整数倍
            - 扣除佣金（万三，最低 5 元）
            - 加上滑点
        """
        if shares <= 0 or shares % LOT_SIZE != 0:
            return False

        actual_price = price * (1 + SLIPPAGE)
        cost = shares * actual_price
        commission = max(cost * COMMISSION_RATE, MIN_COMMISSION)
        total_cost = cost + commission

        if total_cost > self.cash:
            return False

        self.cash -= total_cost

        # 更新持仓（加权平均成本）
        if code in self.positions:
            pos = self.positions[code]
            old_total = pos["shares"] * pos["avg_cost"]
            pos["shares"] += shares
            pos["avg_cost"] = (old_total + cost) / pos["shares"]
            pos["buy_date"] = date  # 更新为最近一次买入日期
        else:
            self.positions[code] = {
                "shares": shares,
                "avg_cost": actual_price,
                "buy_date": date,
            }

        return True

    # ── 卖出 ──

    def sell(self, code: str, shares: int, price: float, date: str, reason: str = "") -> bool:
        """
        卖出股票

        规则:
            - T+1：当日买入不能卖出
            - 扣除佣金 + 印花税
            - 减去滑点
        """
        if code not in self.positions:
            return False

        pos = self.positions[code]
        if shares <= 0 or shares > pos["shares"]:
            return False

        # T+1 检查
        if pos["buy_date"] == date:
            return False

        actual_price = price * (1 - SLIPPAGE)
        revenue = shares * actual_price
        commission = max(revenue * COMMISSION_RATE, MIN_COMMISSION)
        stamp_tax = revenue * STAMP_TAX_RATE
        net_revenue = revenue - commission - stamp_tax

        self.cash += net_revenue

        # 计算盈亏
        cost_basis = pos["avg_cost"] * shares
        pnl = net_revenue - cost_basis

        self.trades.append({
            "code": code,
            "direction": "long",
            "shares": shares,
            "entry_price": round(pos["avg_cost"], 4),
            "exit_price": round(actual_price, 4),
            "entry_date": pos["buy_date"],
            "exit_date": date,
            "pnl": round(pnl, 2),
            "reason": reason,
        })

        pos["shares"] -= shares
        if pos["shares"] == 0:
            del self.positions[code]

        return True

    # ── 估值 ──

    def total_value(self, current_prices: dict | float) -> float:
        """
        计算总资产 = 现金 + 持仓市值

        参数:
            current_prices: 当前价格，可以是 dict {code: price} 或 float（单只股票时）
        """
        position_value = 0
        for code, pos in self.positions.items():
            if isinstance(current_prices, dict):
                price = current_prices.get(code, pos["avg_cost"])
            else:
                price = current_prices
            position_value += pos["shares"] * price
        return self.cash + position_value

    def position_value(self, current_price: float) -> float:
        """持仓市值"""
        return sum(pos["shares"] * current_price for pos in self.positions.values())
