"""MACD 策略

基于 MACD 指标的金叉/死叉交易策略：
    - DIF 上穿 DEA（金叉）→ 买入
    - DIF 下穿 DEA（死叉）→ 卖出

参数:
    fast: 快线周期（默认 12）
    slow: 慢线周期（默认 26）
    signal: 信号线周期（默认 9）
    position_pct: 仓位比例（默认 0.9，即 90% 资金）
"""

from core.strategy import BaseStrategy


class MACDStrategy(BaseStrategy):
    """MACD 金叉/死叉策略"""

    def __init__(self, fast=12, slow=26, signal=9, position_pct=0.9):
        self.fast = fast
        self.slow = slow
        self.signal = signal
        self.position_pct = position_pct

    @property
    def name(self):
        return f"MACD({self.fast}/{self.slow}/{self.signal})"

    @property
    def params(self):
        return {
            "快线周期": self.fast,
            "慢线周期": self.slow,
            "信号线周期": self.signal,
            "仓位比例": f"{self.position_pct * 100:.0f}%",
        }

    def add_indicators(self, data):
        return self.with_macd(data, self.fast, self.slow, self.signal)

    def on_bar(self, ctx):
        if ctx.bar_index < 1 or ctx.prev is None:
            return

        dif = ctx.current["MACD_DIF"]
        dea = ctx.current["MACD_DEA"]
        prev_dif = ctx.prev["MACD_DIF"]
        prev_dea = ctx.prev["MACD_DEA"]

        if any(v != v for v in [dif, dea, prev_dif, prev_dea]):
            return

        # 金叉：DIF 从下方穿越 DEA
        if prev_dif <= prev_dea and dif > dea:
            if ctx.position_shares == 0:
                buy_amount = ctx.cash * self.position_pct
                shares = int(buy_amount / ctx.close / 100) * 100
                if shares >= 100:
                    ctx.buy(shares, reason=f"MACD金叉 DIF>{dea:.2f}")

        # 死叉：DIF 从上方穿越 DEA
        elif prev_dif >= prev_dea and dif < dea:
            if ctx.position_shares > 0:
                ctx.sell_all(reason=f"MACD死叉 DIF<{dea:.2f}")
