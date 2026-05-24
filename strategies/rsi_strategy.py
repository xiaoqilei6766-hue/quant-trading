"""RSI 超买超卖策略

基于 RSI 指标的均值回归交易策略：
    - RSI < 超卖线 且 RSI 拐头向上 → 买入（超卖反弹）
    - RSI > 超买线 或 RSI 拐头向下 → 卖出（超买回落）

参数:
    period: RSI 周期（默认 14）
    oversold: 超卖线（默认 30）
    overbought: 超买线（默认 70）
    position_pct: 仓位比例（默认 0.9）
"""

from core.strategy import BaseStrategy


class RSIStrategy(BaseStrategy):
    """RSI 超买超卖策略"""

    def __init__(self, period=14, oversold=30, overbought=70, position_pct=0.9):
        self.period = period
        self.oversold = oversold
        self.overbought = overbought
        self.position_pct = position_pct

    @property
    def name(self):
        return f"RSI({self.period})"

    @property
    def params(self):
        return {
            "RSI周期": self.period,
            "超卖线": self.oversold,
            "超买线": self.overbought,
            "仓位比例": f"{self.position_pct * 100:.0f}%",
        }

    def add_indicators(self, data):
        return self.with_rsi(data, self.period)

    def on_bar(self, ctx):
        rsi_col = f"RSI_{self.period}"
        if ctx.bar_index < 2:
            return

        rsi = ctx.current[rsi_col]
        prev_rsi = ctx.prev[rsi_col]
        prev2_rsi = ctx.data.iloc[ctx.bar_index - 2][rsi_col]

        if any(v != v for v in [rsi, prev_rsi, prev2_rsi]):
            return

        # RSI 拐头向上：前一根是局部低点
        turning_up = prev_rsi < prev2_rsi and rsi > prev_rsi
        # RSI 拐头向下：前一根是局部高点
        turning_down = prev_rsi > prev2_rsi and rsi < prev_rsi

        # 买入：RSI 在超卖区且拐头向上
        if ctx.position_shares == 0 and rsi < self.oversold and turning_up:
            buy_amount = ctx.cash * self.position_pct
            shares = int(buy_amount / ctx.close / 100) * 100
            if shares >= 100:
                ctx.buy(shares, reason=f"RSI超卖反弹 RSI={rsi:.1f}")

        # 卖出：RSI 超买 或 RSI 拐头向下
        elif ctx.position_shares > 0:
            if rsi > self.overbought:
                ctx.sell_all(reason=f"RSI超买 RSI={rsi:.1f}")
            elif turning_down and rsi > 50:
                ctx.sell_all(reason=f"RSI拐头向下 RSI={rsi:.1f}")
