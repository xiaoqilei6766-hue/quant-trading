"""券商接口抽象层

定义统一的券商接口规范，支持模拟盘和未来真实交易无缝切换。

当前实现:
    PaperBroker — 模拟券商，包装 PaperTrader，所有订单立即成交

未来扩展:
    MiniQMTBroker — 同花顺 miniQMT（xtquant SDK）
    EasyTraderBroker — easytrader（同花顺/通达信客户端）
"""

from __future__ import annotations

import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum

from core.paper_trader import PaperTrader


# ── 枚举和数据类 ──


class OrderSide(Enum):
    BUY = "买入"
    SELL = "卖出"


class OrderStatus(Enum):
    PENDING = "待处理"
    FILLED = "已成交"
    REJECTED = "已拒绝"
    CANCELLED = "已撤销"


@dataclass
class Order:
    """订单"""

    order_id: str
    code: str
    side: OrderSide
    shares: int
    price: float
    status: OrderStatus = OrderStatus.PENDING
    filled_price: float = 0.0
    filled_shares: int = 0
    reason: str = ""
    message: str = ""
    created_at: str = field(default_factory=lambda: datetime.now().isoformat(timespec="seconds"))
    filled_at: str = ""


@dataclass
class AccountInfo:
    """账户信息"""

    total_value: float
    cash: float
    position_value: float
    available_cash: float
    position_count: int
    total_pnl: float
    total_pnl_pct: float


@dataclass
class PositionInfo:
    """持仓信息"""

    code: str
    shares: int
    available_shares: int  # T+1：当日买入的不可卖
    avg_cost: float
    current_price: float
    market_value: float
    pnl: float
    pnl_pct: float


# ── 抽象接口 ──


class BrokerInterface(ABC):
    """券商接口抽象基类"""

    @abstractmethod
    def get_account_info(self, current_prices: dict | None = None) -> AccountInfo:
        """获取账户信息"""

    @abstractmethod
    def get_positions(self, current_prices: dict | None = None) -> list[PositionInfo]:
        """获取持仓列表"""

    @abstractmethod
    def place_order(
        self,
        code: str,
        side: OrderSide,
        shares: int,
        price: float,
        reason: str = "",
    ) -> Order:
        """下单"""

    @abstractmethod
    def cancel_order(self, order_id: str) -> bool:
        """撤单"""

    @abstractmethod
    def get_orders(self) -> list[Order]:
        """获取历史订单"""


# ── 模拟券商实现 ──


class PaperBroker(BrokerInterface):
    """模拟券商 — 包装 PaperTrader，所有订单立即成交"""

    def __init__(self, paper_trader: PaperTrader):
        self.trader = paper_trader
        self._orders: list[Order] = []

    def get_account_info(self, current_prices: dict | None = None) -> AccountInfo:
        prices = current_prices or {}
        summary = self.trader.get_summary(prices)
        return AccountInfo(
            total_value=summary["总资金"],
            cash=summary["现金"],
            position_value=summary["持仓市值"],
            available_cash=summary["现金"],
            position_count=summary["持仓数"],
            total_pnl=summary["总盈亏"],
            total_pnl_pct=summary["总盈亏%"],
        )

    def get_positions(self, current_prices: dict | None = None) -> list[PositionInfo]:
        prices = current_prices or {}
        details = self.trader.get_position_details(prices)
        today = datetime.now().strftime("%Y-%m-%d")

        positions = []
        for d in details:
            # T+1: 当日买入的不可卖出
            available = 0 if d["买入日期"] == today else d["持仓"]
            positions.append(PositionInfo(
                code=d["代码"],
                shares=d["持仓"],
                available_shares=available,
                avg_cost=d["成本价"],
                current_price=d["现价"],
                market_value=d["市值"],
                pnl=d["盈亏"],
                pnl_pct=d["盈亏%"],
            ))
        return positions

    def place_order(
        self,
        code: str,
        side: OrderSide,
        shares: int,
        price: float,
        reason: str = "",
    ) -> Order:
        order_id = str(uuid.uuid4())[:8]
        order = Order(
            order_id=order_id,
            code=code,
            side=side,
            shares=shares,
            price=price,
            reason=reason,
        )

        if side == OrderSide.BUY:
            ok, msg = self.trader.buy(code, shares, price, reason=reason)
        else:
            ok, msg = self.trader.sell(code, shares, price, reason=reason)

        if ok:
            order.status = OrderStatus.FILLED
            order.filled_price = price
            order.filled_shares = shares
            order.filled_at = datetime.now().isoformat(timespec="seconds")
            order.message = msg
        else:
            order.status = OrderStatus.REJECTED
            order.message = msg

        self._orders.append(order)
        return order

    def cancel_order(self, order_id: str) -> bool:
        """模拟盘订单立即成交，无法撤单"""
        return False

    def get_orders(self) -> list[Order]:
        return list(self._orders)
