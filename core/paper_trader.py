"""模拟交易引擎 — 持久化管理模拟盘状态"""

from __future__ import annotations

import json
from datetime import datetime, time
from pathlib import Path

import pandas as pd

from config import (
    PAPER_PORTFOLIO_PATH,
    DEFAULT_CAPITAL,
    LOT_SIZE,
    AUTO_TRADE_DEFAULT_SHARES,
)
from core.portfolio import Portfolio
from core.risk_manager import RiskManager, RiskConfig


# ── A 股交易时间判断 ──

_MARKET_AM_START = time(9, 30)
_MARKET_AM_END = time(11, 30)
_MARKET_PM_START = time(13, 0)
_MARKET_PM_END = time(15, 0)


def is_market_open(now: datetime | None = None) -> bool:
    """判断当前是否为 A 股交易时间（周一至五 9:30-11:30, 13:00-15:00）"""
    now = now or datetime.now()
    if now.weekday() >= 5:  # 周六日
        return False
    t = now.time()
    return (_MARKET_AM_START <= t <= _MARKET_AM_END) or (_MARKET_PM_START <= t <= _MARKET_PM_END)


def market_status_text(now: datetime | None = None) -> str:
    """返回当前交易状态描述"""
    now = now or datetime.now()
    if now.weekday() >= 5:
        return "周末休市"
    t = now.time()
    if t < _MARKET_AM_START:
        return f"盘前等待（{_MARKET_AM_START.strftime('%H:%M')} 开盘）"
    elif _MARKET_AM_START <= t <= _MARKET_AM_END:
        return "交易中（上午）"
    elif _MARKET_AM_END < t < _MARKET_PM_START:
        return "午间休市"
    elif _MARKET_PM_START <= t <= _MARKET_PM_END:
        return "交易中（下午）"
    return "已收盘"


class PaperTrader:
    """模拟交易引擎

    状态持久化到 JSON 文件，每次操作后自动保存。
    复用 Portfolio 处理手续费/滑点/T+1。
    """

    def __init__(self, risk_config: RiskConfig | None = None, path: Path | None = None):
        self.path = path or PAPER_PORTFOLIO_PATH
        self.risk_manager = RiskManager(risk_config)
        self.portfolio = None
        self.trade_log = []
        self.equity_curve = []
        self.created_at = ""
        self.updated_at = ""

        if self.path.exists():
            self._load()
        else:
            self._create(DEFAULT_CAPITAL)

    # ── 生命周期 ──

    def _create(self, initial_capital: float):
        """创建新的模拟盘"""
        self.portfolio = Portfolio(initial_capital)
        self.trade_log = []
        self.equity_curve = []
        self.created_at = datetime.now().isoformat(timespec="seconds")
        self.updated_at = self.created_at
        self._save()

    def reset(self, initial_capital: float = DEFAULT_CAPITAL):
        """重置模拟盘"""
        self._create(initial_capital)

    def _save(self):
        """保存到 JSON"""
        data = {
            "initial_capital": self.portfolio.initial_capital,
            "cash": self.portfolio.cash,
            "positions": self.portfolio.positions,
            "trades": self.portfolio.trades,
            "trade_log": self.trade_log,
            "equity_curve": self.equity_curve,
            "created_at": self.created_at,
            "updated_at": datetime.now().isoformat(timespec="seconds"),
        }
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    def _load(self):
        """从 JSON 加载"""
        with open(self.path, "r", encoding="utf-8") as f:
            data = json.load(f)

        self.portfolio = Portfolio(data["initial_capital"])
        self.portfolio.cash = data["cash"]
        self.portfolio.positions = data.get("positions", {})
        self.portfolio.trades = data.get("trades", [])
        self.trade_log = data.get("trade_log", [])
        self.equity_curve = data.get("equity_curve", [])
        self.created_at = data.get("created_at", "")
        self.updated_at = data.get("updated_at", "")

    # ── 交易 ──

    def buy(
        self,
        code: str,
        shares: int,
        price: float,
        reason: str = "手动买入",
        prev_close: float | None = None,
        stock_name: str = "",
        *,
        _skip_time_check: bool = False,
    ) -> tuple[bool, str]:
        """
        买入股票（含风控检查）

        返回: (是否成功, 说明)
        """
        today = datetime.now().strftime("%Y-%m-%d")
        timestamp = datetime.now().isoformat(timespec="seconds")

        # 非交易时间检查
        if not _skip_time_check and not is_market_open():
            return False, f"非交易时间：{market_status_text()}，无法买入"

        # 估算当前总资产
        portfolio_value = self.portfolio.cash + sum(
            pos["shares"] * pos["avg_cost"]
            for pos in self.portfolio.positions.values()
        )
        today_pnl_pct = self._get_today_pnl_pct()

        # 风控检查
        ok, risk_msg = self.risk_manager.check_buy(
            code=code,
            price=price,
            shares=shares,
            portfolio_value=portfolio_value,
            cash=self.portfolio.cash,
            current_positions=self.portfolio.positions,
            prev_close=prev_close,
            today_pnl_pct=today_pnl_pct,
        )

        if not ok:
            self.trade_log.append({
                "timestamp": timestamp,
                "action": "买入",
                "code": code,
                "name": stock_name,
                "shares": shares,
                "price": price,
                "reason": reason,
                "result": "拒绝",
                "message": f"风控: {risk_msg}",
            })
            self._save()
            return False, f"风控拒绝: {risk_msg}"

        # 执行买入
        success = self.portfolio.buy(code, shares, price, today, reason)
        if not success:
            self.trade_log.append({
                "timestamp": timestamp,
                "action": "买入",
                "code": code,
                "name": stock_name,
                "shares": shares,
                "price": price,
                "reason": reason,
                "result": "失败",
                "message": "资金或手数不足",
            })
            self._save()
            return False, "买入失败: 资金或手数不足"

        cost = shares * price * (1 + 0.002)  # 含滑点估算
        self.trade_log.append({
            "timestamp": timestamp,
            "action": "买入",
            "code": code,
            "name": stock_name,
            "shares": shares,
            "price": round(price, 4),
            "cost": round(cost, 2),
            "reason": reason,
            "result": "成功",
            "message": f"买入 {stock_name}({code}) {shares}股 @ {price:.2f}",
        })
        self._save()
        return True, f"买入成功: {stock_name}({code}) {shares}股 @ {price:.2f}"

    def sell(
        self,
        code: str,
        shares: int,
        price: float,
        reason: str = "手动卖出",
        prev_close: float | None = None,
        stock_name: str = "",
        *,
        _skip_time_check: bool = False,
    ) -> tuple[bool, str]:
        """
        卖出股票（含风控检查）

        返回: (是否成功, 说明)
        """
        today = datetime.now().strftime("%Y-%m-%d")
        timestamp = datetime.now().isoformat(timespec="seconds")

        # 非交易时间检查
        if not _skip_time_check and not is_market_open():
            return False, f"非交易时间：{market_status_text()}，无法卖出"

        # 风控检查
        ok, risk_msg = self.risk_manager.check_sell(
            code=code,
            price=price,
            shares=shares,
            current_positions=self.portfolio.positions,
            prev_close=prev_close,
        )

        if not ok:
            self.trade_log.append({
                "timestamp": timestamp,
                "action": "卖出",
                "code": code,
                "name": stock_name,
                "shares": shares,
                "price": price,
                "reason": reason,
                "result": "拒绝",
                "message": f"风控: {risk_msg}",
            })
            self._save()
            return False, f"风控拒绝: {risk_msg}"

        # 执行卖出
        success = self.portfolio.sell(code, shares, price, today, reason)
        if not success:
            self.trade_log.append({
                "timestamp": timestamp,
                "action": "卖出",
                "code": code,
                "name": stock_name,
                "shares": shares,
                "price": price,
                "reason": reason,
                "result": "失败",
                "message": "T+1 或其他限制",
            })
            self._save()
            return False, "卖出失败: T+1 或其他限制"

        revenue = shares * price * (1 - 0.002)
        self.trade_log.append({
            "timestamp": timestamp,
            "action": "卖出",
            "code": code,
            "name": stock_name,
            "shares": shares,
            "price": round(price, 4),
            "revenue": round(revenue, 2),
            "reason": reason,
            "result": "成功",
            "message": f"卖出 {stock_name}({code}) {shares}股 @ {price:.2f}",
        })
        self._save()
        return True, f"卖出成功: {stock_name}({code}) {shares}股 @ {price:.2f}"

    # ── 自动交易 ──

    def auto_trade_from_signals(
        self,
        signals: list[dict],
        stock_list_df: pd.DataFrame,
    ) -> list[dict]:
        """
        根据信号自动执行交易

        参数:
            signals: [{代码, 名称, 最新价, 信号类型, 信号原因, 信号强度}]
            stock_list_df: 全市场行情（用于获取昨收价）

        返回: [{代码, 名称, 操作, 结果, 原因}]
        """
        results = []

        # 估算总资产用于计算买入股数
        portfolio_value = self.portfolio.cash + sum(
            pos["shares"] * pos["avg_cost"]
            for pos in self.portfolio.positions.values()
        )

        for sig in signals:
            code = str(sig.get("代码", ""))
            name = str(sig.get("名称", ""))
            price = float(sig.get("最新价", 0))
            signal_type = sig.get("信号类型", "")
            signal_reason = sig.get("信号原因", "")

            if price <= 0:
                continue

            prev_close = self._get_prev_close(code, stock_list_df)

            if signal_type == "买入":
                # 计算买入股数：总资产的 10%，向下取整到 100 股
                target_value = portfolio_value * 0.10
                shares = int(target_value / price / LOT_SIZE) * LOT_SIZE
                if shares < LOT_SIZE:
                    shares = LOT_SIZE

                ok, msg = self.buy(
                    code=code,
                    shares=shares,
                    price=price,
                    reason=f"信号自动买入: {signal_reason}",
                    prev_close=prev_close,
                    stock_name=name,
                )
                results.append({
                    "代码": code,
                    "名称": name,
                    "操作": "买入",
                    "股数": shares,
                    "价格": price,
                    "结果": "成功" if ok else "失败",
                    "原因": msg,
                })

            elif signal_type == "卖出":
                if code in self.portfolio.positions:
                    pos = self.portfolio.positions[code]
                    ok, msg = self.sell(
                        code=code,
                        shares=pos["shares"],
                        price=price,
                        reason=f"信号自动卖出: {signal_reason}",
                        prev_close=prev_close,
                        stock_name=name,
                    )
                    results.append({
                        "代码": code,
                        "名称": name,
                        "操作": "卖出",
                        "股数": pos["shares"],
                        "价格": price,
                        "结果": "成功" if ok else "失败",
                        "原因": msg,
                    })

        return results

    # ── 行情刷新 ──

    def refresh_prices(self, stock_list_df: pd.DataFrame) -> dict:
        """
        刷新持仓股的最新价格，记录权益快照

        返回: {code: current_price}
        """
        current_prices = {}

        if stock_list_df is not None and not stock_list_df.empty:
            for code in self.portfolio.positions:
                price = self._get_live_price(code, stock_list_df)
                if price:
                    current_prices[code] = price

        self._record_equity_snapshot(current_prices)
        self._save()
        return current_prices

    def _record_equity_snapshot(self, current_prices: dict):
        """记录当日权益快照"""
        today = datetime.now().strftime("%Y-%m-%d")

        total_value = self.portfolio.total_value(current_prices)
        position_value = sum(
            pos["shares"] * current_prices.get(code, pos["avg_cost"])
            for code, pos in self.portfolio.positions.items()
        )

        # 计算今日盈亏
        prev_value = self.equity_curve[-1]["total_value"] if self.equity_curve else self.portfolio.initial_capital
        daily_pnl = total_value - prev_value
        daily_pnl_pct = daily_pnl / prev_value if prev_value > 0 else 0

        snapshot = {
            "date": today,
            "total_value": round(total_value, 2),
            "cash": round(self.portfolio.cash, 2),
            "position_value": round(position_value, 2),
            "daily_pnl": round(daily_pnl, 2),
            "daily_pnl_pct": round(daily_pnl_pct * 100, 4),
        }

        # 同一天覆盖，不同天追加
        if self.equity_curve and self.equity_curve[-1]["date"] == today:
            self.equity_curve[-1] = snapshot
        else:
            self.equity_curve.append(snapshot)

    # ── 查询方法（供 UI 使用）──

    def get_position_details(self, current_prices: dict) -> list[dict]:
        """获取持仓明细"""
        details = []
        for code, pos in self.portfolio.positions.items():
            price = current_prices.get(code, pos["avg_cost"])
            market_value = pos["shares"] * price
            cost_value = pos["shares"] * pos["avg_cost"]
            pnl = market_value - cost_value
            pnl_pct = (price - pos["avg_cost"]) / pos["avg_cost"] if pos["avg_cost"] > 0 else 0

            details.append({
                "代码": code,
                "持仓": pos["shares"],
                "成本价": round(pos["avg_cost"], 4),
                "现价": round(price, 2),
                "市值": round(market_value, 2),
                "盈亏": round(pnl, 2),
                "盈亏%": round(pnl_pct * 100, 2),
                "买入日期": pos.get("buy_date", ""),
            })
        return details

    def get_summary(self, current_prices: dict) -> dict:
        """获取账户摘要"""
        position_value = sum(
            pos["shares"] * current_prices.get(code, pos["avg_cost"])
            for code, pos in self.portfolio.positions.items()
        )
        total_value = self.portfolio.cash + position_value
        total_pnl = total_value - self.portfolio.initial_capital
        total_pnl_pct = total_pnl / self.portfolio.initial_capital if self.portfolio.initial_capital > 0 else 0

        # 今日盈亏
        prev_value = self.equity_curve[-2]["total_value"] if len(self.equity_curve) >= 2 else self.portfolio.initial_capital
        today_pnl = total_value - prev_value if self.equity_curve else 0
        today_pnl_pct = today_pnl / prev_value if prev_value > 0 else 0

        return {
            "总资金": round(total_value, 2),
            "现金": round(self.portfolio.cash, 2),
            "持仓市值": round(position_value, 2),
            "持仓数": len(self.portfolio.positions),
            "总盈亏": round(total_pnl, 2),
            "总盈亏%": round(total_pnl_pct * 100, 2),
            "今日盈亏": round(today_pnl, 2),
            "今日盈亏%": round(today_pnl_pct * 100, 2),
        }

    # ── 内部方法 ──

    def _get_prev_close(self, code: str, stock_list_df: pd.DataFrame) -> float | None:
        """从行情数据获取昨收价"""
        if stock_list_df is None or stock_list_df.empty:
            return None

        row = stock_list_df[stock_list_df["代码"] == code]
        if row.empty:
            return None

        row = row.iloc[0]

        # 尝试直接获取昨收列
        for col in ["昨收", "昨日收盘"]:
            if col in row.index:
                val = row[col]
                try:
                    v = float(val)
                    if v > 0:
                        return v
                except (ValueError, TypeError):
                    pass

        # 通过涨跌幅反推
        try:
            price = float(row.get("最新价", 0))
            change_pct = float(row.get("涨跌幅", 0))
            if price > 0 and change_pct != -100:
                return price / (1 + change_pct / 100)
        except (ValueError, TypeError):
            pass

        return None

    def _get_live_price(self, code: str, stock_list_df: pd.DataFrame) -> float | None:
        """从行情数据获取最新价"""
        if stock_list_df is None or stock_list_df.empty:
            return None

        row = stock_list_df[stock_list_df["代码"] == code]
        if row.empty:
            return None

        try:
            price = float(row.iloc[0].get("最新价", 0))
            return price if price > 0 else None
        except (ValueError, TypeError):
            return None

    def _get_today_pnl_pct(self) -> float:
        """获取今日盈亏百分比"""
        if not self.equity_curve:
            return 0.0

        today = datetime.now().strftime("%Y-%m-%d")
        # 如果今天已有快照，用上一条快照作为基准
        if self.equity_curve[-1]["date"] == today and len(self.equity_curve) >= 2:
            prev_value = self.equity_curve[-2]["total_value"]
        elif self.equity_curve[-1]["date"] != today:
            prev_value = self.equity_curve[-1]["total_value"]
        else:
            return 0.0

        current_value = self.portfolio.cash + sum(
            pos["shares"] * pos["avg_cost"]
            for pos in self.portfolio.positions.values()
        )

        return (current_value - prev_value) / prev_value if prev_value > 0 else 0.0
