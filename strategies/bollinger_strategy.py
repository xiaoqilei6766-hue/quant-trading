"""布林带突破策略

基于布林带（Bollinger Bands）的均值回归策略：
    - 价格跌破下轨 → 买入（超卖反弹预期）
    - 价格突破上轨 → 卖出（超买回落预期）

参数:
    period: 布林带周期（默认 20）
    std_dev: 标准差倍数（默认 2）
    position_pct: 仓位比例（默认 0.9）
"""

from core.strategy import BaseStrategy


class BollingerStrategy(BaseStrategy):
    """布林带突破策略"""

    def __init__(self, period=20, std_dev=2, position_pct=0.9):
        self.period = period
        self.std_dev = std_dev
        self.position_pct = position_pct

    @property
    def name(self):
        return f"布林带({self.period}, {self.std_dev}σ)"

    @property
    def params(self):
        return {
            "周期": self.period,
            "标准差倍数": self.std_dev,
            "仓位比例": f"{self.position_pct * 100:.0f}%",
        }

    def add_indicators(self, data):
        return self.with_bollinger(data, self.period, self.std_dev)

    def on_bar(self, ctx):
        if ctx.bar_index < 1 or ctx.prev is None:
            return

        close = ctx.close
        prev_close = ctx.prev_close
        upper = ctx.current["BOLL_HIGH"]
        lower = ctx.current["BOLL_LOW"]
        prev_lower = ctx.prev["BOLL_LOW"]
        prev_upper = ctx.prev["BOLL_HIGH"]

        if any(v != v for v in [upper, lower, prev_lower, prev_upper]):
            return

        # 买入：前一日收盘在下轨之下，今日收盘回到下轨之上（触底反弹）
        if ctx.position_shares == 0:
            if prev_close <= prev_lower and close > lower:
                buy_amount = ctx.cash * self.position_pct
                shares = int(buy_amount / ctx.close / 100) * 100
                if shares >= 100:
                    ctx.buy(shares, reason=f"触下轨反弹 ¥{close:.2f}")

        # 卖出：收盘价突破上轨
        elif ctx.position_shares > 0:
            if close >= upper:
                ctx.sell_all(reason=f"触上轨卖出 ¥{close:.2f}")
