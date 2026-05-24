"""策略基类 + 运行上下文"""

from dataclasses import dataclass, field
from typing import Optional

import pandas as pd

from .indicators import add_ma, add_ema, add_macd, add_rsi, add_bollinger, add_kdj, add_atr


@dataclass
class Trade:
    """一笔已完成的交易记录"""
    code: str
    direction: str          # "long"
    shares: int
    entry_price: float
    exit_price: float
    entry_date: str
    exit_date: str
    pnl: float             # 净盈亏（扣除手续费后）
    reason: str            # 卖出原因


@dataclass
class Context:
    """策略运行上下文，由回测引擎在每根 K 线前更新"""
    data: pd.DataFrame           # 完整行情数据（含指标列）
    bar_index: int = 0           # 当前 K 线索引
    portfolio: object = None     # Portfolio 实例
    code: str = ""               # 股票代码

    # ── 便捷属性 ──

    @property
    def current(self) -> pd.Series:
        """当前 K 线数据"""
        return self.data.iloc[self.bar_index]

    @property
    def prev(self) -> Optional[pd.Series]:
        """前一根 K 线数据（第一根返回 None）"""
        if self.bar_index > 0:
            return self.data.iloc[self.bar_index - 1]
        return None

    @property
    def date(self) -> str:
        return str(self.current["日期"])[:10]

    @property
    def open(self) -> float:
        return float(self.current["开盘"])

    @property
    def close(self) -> float:
        return float(self.current["收盘"])

    @property
    def high(self) -> float:
        return float(self.current["最高"])

    @property
    def low(self) -> float:
        return float(self.current["最低"])

    @property
    def volume(self) -> float:
        return float(self.current["成交量"])

    @property
    def prev_close(self) -> Optional[float]:
        if self.bar_index > 0:
            return float(self.data.iloc[self.bar_index - 1]["收盘"])
        return None

    @property
    def cash(self) -> float:
        return self.portfolio.cash

    @property
    def total_value(self) -> float:
        return self.portfolio.total_value(self.close)

    @property
    def position_shares(self) -> int:
        """当前持仓股数"""
        pos = self.portfolio.positions.get(self.code)
        return pos["shares"] if pos else 0

    # ── 交易接口 ──

    def buy(self, shares: int, reason: str = "") -> bool:
        """买入指定股数（必须是 100 的整数倍）"""
        return self.portfolio.buy(
            self.code, shares, self.close, self.date, reason
        )

    def sell(self, shares: int, reason: str = "") -> bool:
        """卖出指定股数"""
        return self.portfolio.sell(
            self.code, shares, self.close, self.date, reason
        )

    def sell_all(self, reason: str = "") -> bool:
        """清仓"""
        shares = self.position_shares
        if shares > 0:
            return self.sell(shares, reason)
        return False


class BaseStrategy:
    """
    策略基类

    子类需实现:
        - name (属性): 策略名称
        - on_bar(context): 每根 K 线的交易逻辑

    可选覆盖:
        - params (属性): 可调参数字典
        - add_indicators(data): 在数据上添加技术指标
    """

    @property
    def name(self) -> str:
        return self.__class__.__name__

    @property
    def params(self) -> dict:
        """策略可调参数，子类覆盖"""
        return {}

    def add_indicators(self, data: pd.DataFrame) -> pd.DataFrame:
        """
        在行情数据上添加技术指标列。
        子类覆盖此方法来自定义所需指标。
        """
        return data

    def on_bar(self, ctx: Context):
        """
        每根 K 线触发，子类必须实现。

        在 ctx 上可以:
            - 读取行情: ctx.open/close/high/low/volume
            - 读取指标: ctx.current["MA_5"]
            - 查看持仓: ctx.position_shares, ctx.cash
            - 下单: ctx.buy(shares), ctx.sell(shares)
        """
        raise NotImplementedError

    # ── 快捷指标方法 ──

    def with_ma(self, data, periods=(5, 10, 20, 60)):
        return add_ma(data, periods)

    def with_ema(self, data, periods=(12, 26)):
        return add_ema(data, periods)

    def with_macd(self, data, fast=12, slow=26, signal=9):
        return add_macd(data, fast, slow, signal)

    def with_rsi(self, data, period=14):
        return add_rsi(data, period)

    def with_bollinger(self, data, period=20, std_dev=2):
        return add_bollinger(data, period, std_dev)

    def with_kdj(self, data, period=9):
        return add_kdj(data, period)

    def with_atr(self, data, period=14):
        return add_atr(data, period)
