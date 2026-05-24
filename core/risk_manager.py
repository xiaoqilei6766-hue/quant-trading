"""风控管理模块 — 所有交易执行前的规则检查"""

from __future__ import annotations

from dataclasses import dataclass

from config import (
    MAX_SINGLE_POSITION_PCT,
    MAX_TOTAL_POSITIONS,
    DAILY_MAX_LOSS_PCT,
    MAX_TOTAL_POSITION_PCT,
    PRICE_LIMIT,
    LOT_SIZE,
)


@dataclass
class RiskConfig:
    """风控参数"""

    max_single_position_pct: float = MAX_SINGLE_POSITION_PCT
    max_total_positions: int = MAX_TOTAL_POSITIONS
    daily_max_loss_pct: float = DAILY_MAX_LOSS_PCT
    max_total_position_pct: float = MAX_TOTAL_POSITION_PCT
    price_limit: float = PRICE_LIMIT


class RiskManager:
    """风控管理器 — 无状态，每次检查传入所有数据"""

    def __init__(self, config: RiskConfig | None = None):
        self.config = config or RiskConfig()

    def check_buy(
        self,
        code: str,
        price: float,
        shares: int,
        portfolio_value: float,
        cash: float,
        current_positions: dict,
        prev_close: float | None = None,
        today_pnl_pct: float = 0.0,
    ) -> tuple[bool, str]:
        """
        检查买入是否通过风控

        返回: (是否允许, 原因说明)
        """
        cfg = self.config

        # 1. 涨停检查
        if prev_close and prev_close > 0:
            change_pct = (price - prev_close) / prev_close
            if change_pct >= cfg.price_limit - 0.001:
                return False, f"涨停限制：涨幅 {change_pct:.1%}，无法买入"

        # 2. 持仓数检查（仅新股票计入）
        if code not in current_positions:
            if len(current_positions) >= cfg.max_total_positions:
                return False, f"持仓数限制：已达上限 {cfg.max_total_positions} 只"

        # 3. 单票仓位检查
        existing_value = 0
        if code in current_positions:
            pos = current_positions[code]
            existing_value = pos["shares"] * pos.get("avg_cost", price)

        new_cost = shares * price
        total_position_value = existing_value + new_cost

        if portfolio_value > 0:
            position_pct = total_position_value / portfolio_value
            if position_pct > cfg.max_single_position_pct:
                max_shares = int(
                    (cfg.max_single_position_pct * portfolio_value - existing_value)
                    / price
                    / LOT_SIZE
                ) * LOT_SIZE
                return (
                    False,
                    f"单票仓位限制：买入后占比 {position_pct:.1%}，"
                    f"超过上限 {cfg.max_single_position_pct:.0%}（最多可买 {max_shares} 股）",
                )

        # 4. 总仓位检查
        total_existing = sum(
            pos["shares"] * pos.get("avg_cost", price)
            for pos in current_positions.values()
        )
        total_with_new = total_existing + new_cost

        if portfolio_value > 0:
            total_pct = total_with_new / portfolio_value
            if total_pct > cfg.max_total_position_pct:
                return (
                    False,
                    f"总仓位限制：买入后总仓位 {total_pct:.1%}，"
                    f"超过上限 {cfg.max_total_position_pct:.0%}",
                )

        # 5. 现金检查（加 0.1% 手续费缓冲）
        estimated_cost = new_cost * 1.001
        if estimated_cost > cash:
            return False, f"现金不足：需要约 {estimated_cost:.2f}，可用 {cash:.2f}"

        # 6. 日亏损检查
        if today_pnl_pct <= -cfg.daily_max_loss_pct:
            return (
                False,
                f"日亏损限制：今日亏损 {today_pnl_pct:.1%}，"
                f"已达上限 {cfg.daily_max_loss_pct:.0%}",
            )

        return True, "通过"

    def check_sell(
        self,
        code: str,
        price: float,
        shares: int,
        current_positions: dict,
        prev_close: float | None = None,
    ) -> tuple[bool, str]:
        """
        检查卖出是否通过风控

        返回: (是否允许, 原因说明)
        """
        cfg = self.config

        # 1. 持仓检查
        if code not in current_positions:
            return False, "无持仓：该股票没有持仓"

        pos = current_positions[code]

        # 2. 股数检查
        if shares <= 0 or shares > pos["shares"]:
            return False, f"股数错误：持仓 {pos['shares']} 股，请求卖出 {shares} 股"

        # 3. 跌停检查
        if prev_close and prev_close > 0:
            change_pct = (price - prev_close) / prev_close
            if change_pct <= -(cfg.price_limit - 0.001):
                return False, f"跌停限制：跌幅 {change_pct:.1%}，无法卖出"

        return True, "通过"
