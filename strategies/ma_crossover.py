"""均线交叉策略

经典双均线策略：
    - 短期均线上穿长期均线 → 买入（金叉）
    - 短期均线下穿长期均线 → 卖出（死叉）

参数:
    short_period: 短期均线周期（默认 5）
    long_period: 长期均线周期（默认 20）
    position_pct: 仓位比例（默认 0.9，即 90% 资金）
"""

from core.strategy import BaseStrategy


class MACrossoverStrategy(BaseStrategy):
    """均线交叉策略"""

    def __init__(self, short_period=5, long_period=20, position_pct=0.9):
        self.short_period = short_period
        self.long_period = long_period
        self.position_pct = position_pct

    @property
    def name(self):
        return f"均线交叉(MA{self.short_period}/{self.long_period})"

    @property
    def params(self):
        return {
            "短期均线": self.short_period,
            "长期均线": self.long_period,
            "仓位比例": f"{self.position_pct * 100:.0f}%",
        }

    def add_indicators(self, data):
        return self.with_ma(data, (self.short_period, self.long_period))

    def on_bar(self, ctx):
        short_col = f"MA_{self.short_period}"
        long_col = f"MA_{self.long_period}"

        # 需要至少前一根 K 线的数据来判断交叉
        if ctx.bar_index < 1 or ctx.prev is None:
            return

        # 获取均线值
        short_ma = ctx.current[short_col]
        long_ma = ctx.current[long_col]
        prev_short = ctx.prev[short_col]
        prev_long = ctx.prev[long_col]

        # 跳过 NaN
        if any(v != v for v in [short_ma, long_ma, prev_short, prev_long]):
            return

        # 金叉：短均线从下方穿越长均线
        if prev_short <= prev_long and short_ma > long_ma:
            if ctx.position_shares == 0:
                # 计算可买股数（100 的整数倍）
                buy_amount = ctx.cash * self.position_pct
                shares = int(buy_amount / ctx.close / 100) * 100
                if shares >= 100:
                    ctx.buy(shares, reason=f"金叉 MA{self.short_period}>{self.long_period}")

        # 死叉：短均线从上方穿越长均线
        elif prev_short >= prev_long and short_ma < long_ma:
            if ctx.position_shares > 0:
                ctx.sell_all(reason=f"死叉 MA{self.short_period}<{self.long_period}")
