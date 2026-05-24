"""回测引擎

事件驱动设计：逐日遍历，每根 K 线调用策略的 on_bar 方法。
支持 A 股 T+1 规则、手续费、印花税、滑点。
"""

import pandas as pd

from .strategy import BaseStrategy, Context, Trade
from .portfolio import Portfolio
from .metrics import compute_metrics


class BacktestResult:
    """回测结果容器"""

    def __init__(self, metrics, trades, equity_curve, data, benchmark, strategy_name):
        self.metrics = metrics           # dict，绩效指标
        self.trades = trades             # list[dict]，交易记录
        self.equity_curve = equity_curve # DataFrame，每日净值
        self.data = data                 # DataFrame，含指标的行情数据
        self.benchmark = benchmark       # DataFrame，基准数据
        self.strategy_name = strategy_name


class BacktestEngine:
    """
    回测引擎

    用法:
        engine = BacktestEngine(initial_capital=100000)
        result = engine.run(strategy, data, code="000001")
    """

    def __init__(self, initial_capital: float = 100000.0):
        self.initial_capital = initial_capital

    def run(
        self,
        strategy: BaseStrategy,
        data: pd.DataFrame,
        code: str = "",
        benchmark_data: pd.DataFrame = None,
    ) -> BacktestResult:
        """
        运行回测

        参数:
            strategy: 策略实例
            data: 日线行情 DataFrame（需包含 日期/开盘/收盘/最高/最低/成交量 列）
            code: 股票代码
            benchmark_data: 基准数据（可选）

        返回:
            BacktestResult
        """
        if data is None or data.empty:
            raise ValueError("行情数据为空，请检查股票代码和日期范围")

        # 重置索引
        data = data.reset_index(drop=True)

        # 添加技术指标
        data = strategy.add_indicators(data)

        # 初始化组合和上下文
        portfolio = Portfolio(self.initial_capital)
        ctx = Context(data=data, portfolio=portfolio, code=code)

        # 逐日回测
        equity_curve = []
        for i in range(len(data)):
            ctx.bar_index = i

            # 执行策略
            strategy.on_bar(ctx)

            # 记录每日净值
            total = portfolio.total_value(ctx.close)
            prev_total = equity_curve[-1]["total_value"] if equity_curve else self.initial_capital
            daily_return = (total - prev_total) / prev_total if prev_total > 0 else 0

            equity_curve.append({
                "date": data.iloc[i]["日期"],
                "total_value": round(total, 2),
                "cash": round(portfolio.cash, 2),
                "position_value": round(portfolio.position_value(ctx.close), 2),
                "return_pct": round(daily_return * 100, 4),
            })

        # 转换交易记录为 Trade 对象列表
        trades = [Trade(**t) for t in portfolio.trades]

        # 计算绩效
        benchmark_prices = None
        if benchmark_data is not None and not benchmark_data.empty and "收盘" in benchmark_data.columns:
            benchmark_prices = benchmark_data["收盘"]

        metrics = compute_metrics(equity_curve, trades, benchmark_prices)

        equity_df = pd.DataFrame(equity_curve)

        return BacktestResult(
            metrics=metrics,
            trades=trades,
            equity_curve=equity_df,
            data=data,
            benchmark=benchmark_data,
            strategy_name=strategy.name,
        )
