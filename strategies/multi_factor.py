"""多因子动量策略

综合多个技术指标打分，得分超过阈值买入，低于阈值卖出。

评分规则（每项 +1 或 -1）：
    - MA 趋势：价格在 MA 之上 +1，之下 -1
    - MACD 方向：DIF > DEA +1，DIF < DEA -1
    - RSI 位置：RSI 在 40-60 中性区间 0，<40 超卖 +1，>60 超买 -1

参数:
    ma_period: 均线周期（默认 20）
    rsi_period: RSI 周期（默认 14）
    buy_threshold: 买入阈值（默认 2，即至少 2 个因子看多）
    sell_threshold: 卖出阈值（默认 0，即因子得分 ≤ 0 时卖出）
    position_pct: 仓位比例（默认 0.9）
"""

from core.strategy import BaseStrategy


class MultiFactorStrategy(BaseStrategy):
    """多因子动量策略"""

    def __init__(self, ma_period=20, rsi_period=14, buy_threshold=2,
                 sell_threshold=0, position_pct=0.9):
        self.ma_period = ma_period
        self.rsi_period = rsi_period
        self.buy_threshold = buy_threshold
        self.sell_threshold = sell_threshold
        self.position_pct = position_pct

    @property
    def name(self):
        return f"多因子(MA{self.ma_period}+MACD+RSI{self.rsi_period})"

    @property
    def params(self):
        return {
            "均线周期": self.ma_period,
            "RSI周期": self.rsi_period,
            "买入阈值": self.buy_threshold,
            "卖出阈值": self.sell_threshold,
            "仓位比例": f"{self.position_pct * 100:.0f}%",
        }

    def add_indicators(self, data):
        data = self.with_ma(data, (self.ma_period,))
        data = self.with_macd(data)
        data = self.with_rsi(data, self.rsi_period)
        return data

    def _score(self, ctx):
        """计算综合因子得分"""
        score = 0
        reasons = []

        ma_col = f"MA_{self.ma_period}"
        rsi_col = f"RSI_{self.rsi_period}"

        close = ctx.close
        ma_val = ctx.current[ma_col]
        dif = ctx.current["MACD_DIF"]
        dea = ctx.current["MACD_DEA"]
        rsi = ctx.current[rsi_col]

        if any(v != v for v in [ma_val, dif, dea, rsi]):
            return 0, "指标计算中"

        # 因子1：MA 趋势
        if close > ma_val:
            score += 1
            reasons.append("价格>MA")
        else:
            score -= 1
            reasons.append("价格<MA")

        # 因子2：MACD 方向
        if dif > dea:
            score += 1
            reasons.append("MACD多头")
        else:
            score -= 1
            reasons.append("MACD空头")

        # 因子3：RSI 位置
        if rsi < 40:
            score += 1
            reasons.append(f"RSI超卖({rsi:.0f})")
        elif rsi > 60:
            score -= 1
            reasons.append(f"RSI超买({rsi:.0f})")
        else:
            reasons.append(f"RSI中性({rsi:.0f})")

        return score, " | ".join(reasons)

    def on_bar(self, ctx):
        if ctx.bar_index < self.ma_period:
            return

        score, reasons = self._score(ctx)

        # 买入：得分 >= 阈值 且无持仓
        if ctx.position_shares == 0 and score >= self.buy_threshold:
            buy_amount = ctx.cash * self.position_pct
            shares = int(buy_amount / ctx.close / 100) * 100
            if shares >= 100:
                ctx.buy(shares, reason=f"多因子买入(得分{score}) {reasons}")

        # 卖出：得分 <= 阈值 且有持仓
        elif ctx.position_shares > 0 and score <= self.sell_threshold:
            ctx.sell_all(reason=f"多因子卖出(得分{score}) {reasons}")
