"""回测系统页面"""

import sys
from pathlib import Path

import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

sys.path.insert(0, str(Path(__file__).parent.parent))

from core.data_fetcher import DataFetcher
from core.backtest_engine import BacktestEngine
from strategies import STRATEGIES
from config import DEFAULT_CAPITAL, DEFAULT_START_DATE, DEFAULT_END_DATE
from core.theme import apply_theme, page_header, section_title, kpi_cards, pnl_class

st.set_page_config(page_title="回测系统", page_icon="🔄", layout="wide")
apply_theme()
page_header("回测系统", "策略回测", "badge-blue")

# ── 侧边栏参数 ──

st.sidebar.header("回测参数")

stock_code = st.sidebar.text_input("股票代码", value="000001", help="6 位 A 股代码")

col1, col2 = st.sidebar.columns(2)
start_date = col1.text_input("开始日期", value=DEFAULT_START_DATE, help="YYYYMMDD")
end_date = col2.text_input("结束日期", value=DEFAULT_END_DATE, help="YYYYMMDD")

initial_capital = st.sidebar.number_input(
    "初始资金", value=float(DEFAULT_CAPITAL), min_value=10000.0, step=10000.0, format="%.0f"
)

st.sidebar.divider()
st.sidebar.subheader("策略参数")

strategy_names = list(STRATEGIES.keys())
strategy_name = st.sidebar.selectbox("策略", strategy_names)

# ── 动态策略参数面板 ──

if strategy_name == "均线交叉":
    short_period = st.sidebar.slider("短期均线", 2, 30, 5)
    long_period = st.sidebar.slider("长期均线", 5, 120, 20)
    position_pct = st.sidebar.slider("仓位比例", 0.1, 1.0, 0.9, step=0.1)
    strategy = STRATEGIES[strategy_name](
        short_period=short_period,
        long_period=long_period,
        position_pct=position_pct,
    )

elif strategy_name == "MACD":
    fast = st.sidebar.slider("快线周期", 5, 20, 12)
    slow = st.sidebar.slider("慢线周期", 15, 40, 26)
    signal = st.sidebar.slider("信号线周期", 5, 15, 9)
    position_pct = st.sidebar.slider("仓位比例", 0.1, 1.0, 0.9, step=0.1)
    strategy = STRATEGIES[strategy_name](
        fast=fast, slow=slow, signal=signal, position_pct=position_pct,
    )

elif strategy_name == "RSI":
    period = st.sidebar.slider("RSI 周期", 5, 30, 14)
    oversold = st.sidebar.slider("超卖线", 10, 40, 30)
    overbought = st.sidebar.slider("超买线", 60, 90, 70)
    position_pct = st.sidebar.slider("仓位比例", 0.1, 1.0, 0.9, step=0.1)
    strategy = STRATEGIES[strategy_name](
        period=period, oversold=oversold, overbought=overbought,
        position_pct=position_pct,
    )

elif strategy_name == "布林带":
    period = st.sidebar.slider("布林带周期", 5, 60, 20)
    std_dev = st.sidebar.slider("标准差倍数", 1.0, 3.0, 2.0, step=0.5)
    position_pct = st.sidebar.slider("仓位比例", 0.1, 1.0, 0.9, step=0.1)
    strategy = STRATEGIES[strategy_name](
        period=period, std_dev=int(std_dev), position_pct=position_pct,
    )

elif strategy_name == "多因子":
    ma_period = st.sidebar.slider("均线周期", 5, 60, 20)
    rsi_period = st.sidebar.slider("RSI 周期", 5, 30, 14)
    buy_threshold = st.sidebar.slider("买入阈值", 1, 3, 2)
    sell_threshold = st.sidebar.slider("卖出阈值", -1, 1, 0)
    position_pct = st.sidebar.slider("仓位比例", 0.1, 1.0, 0.9, step=0.1)
    strategy = STRATEGIES[strategy_name](
        ma_period=ma_period, rsi_period=rsi_period,
        buy_threshold=buy_threshold, sell_threshold=sell_threshold,
        position_pct=position_pct,
    )

run_backtest = st.sidebar.button("🚀 开始回测", type="primary", use_container_width=True)

# ── 主区域 ──

if not run_backtest:
    st.info("👈 在左侧设置参数后点击「开始回测」")
    st.stop()

# 获取数据并运行回测
with st.spinner("正在获取行情数据..."):
    try:
        fetcher = DataFetcher()
        data = fetcher.fetch_stock_daily(stock_code, start_date, end_date)
    except Exception as e:
        st.error(f"数据获取失败: {e}")
        st.stop()

if data.empty:
    st.warning("未获取到数据，请检查股票代码和日期范围")
    st.stop()

with st.spinner("正在运行回测..."):
    engine = BacktestEngine(initial_capital=initial_capital)
    result = engine.run(strategy, data, code=stock_code)

# ── 绩效指标卡片 ──

m = result.metrics
section_title(f"回测结果 — {result.strategy_name}")

ret = float(m['总收益率'])
dd = float(m['最大回撤'])
kpi_cards([
    {"label": "总收益率", "value": f"{m['总收益率']}%", "delta": f"{m['总收益率']}%",
     "direction": "up" if ret >= 0 else "down"},
    {"label": "年化收益率", "value": f"{m['年化收益率']}%"},
    {"label": "最大回撤", "value": f"{m['最大回撤']}%", "direction": "down" if dd < 0 else "flat"},
    {"label": "夏普比率", "value": f"{m['夏普比率']}"},
    {"label": "胜率", "value": f"{m['胜率']}%"},
])
kpi_cards([
    {"label": "初始资金", "value": f"¥{m['初始资金']:,.0f}"},
    {"label": "最终资金", "value": f"¥{m['最终资金']:,.0f}"},
    {"label": "总交易次数", "value": f"{m['总交易次数']}"},
    {"label": "盈亏比", "value": f"{m['盈亏比']}"},
    {"label": "交易天数", "value": f"{m['交易天数']}"},
])

st.divider()

# ── 净值曲线 ──

section_title("净值曲线")

fig_equity = go.Figure()
fig_equity.add_trace(go.Scatter(
    x=result.equity_curve["date"],
    y=result.equity_curve["total_value"],
    name="策略净值",
    line=dict(color="#1f77b4", width=2),
))
fig_equity.add_hline(y=initial_capital, line_dash="dash", line_color="gray",
                      annotation_text="初始资金")
fig_equity.update_layout(
    height=400,
    xaxis_title="日期",
    yaxis_title="总资产 (¥)",
    hovermode="x unified",
    margin=dict(l=20, r=20, t=20, b=20),
    plot_bgcolor="#ffffff",
    paper_bgcolor="#ffffff",
    font=dict(color="#475569"),
    xaxis=dict(showgrid=True, gridcolor="rgba(0,0,0,0.06)"),
    yaxis=dict(showgrid=True, gridcolor="rgba(0,0,0,0.06)"),
)
st.plotly_chart(fig_equity, use_container_width=True)

st.divider()

# ── K 线图 + 指标 + 买卖点 ──

section_title("K 线图")

backtest_data = result.data
fig_kline = make_subplots(
    rows=2, cols=1, shared_xaxes=True,
    vertical_spacing=0.05, row_heights=[0.7, 0.3],
)

# K 线
fig_kline.add_trace(go.Candlestick(
    x=backtest_data["日期"],
    open=backtest_data["开盘"],
    high=backtest_data["最高"],
    low=backtest_data["最低"],
    close=backtest_data["收盘"],
    name="K 线",
    increasing_line_color="red",
    decreasing_line_color="green",
), row=1, col=1)

# 根据策略类型添加指标线
overlay_traces = []

# MA 均线（均线交叉 / 多因子）
for col_name, color in [("MA_5", "orange"), ("MA_10", "blue"),
                        ("MA_20", "purple"), ("MA_60", "brown")]:
    if col_name in backtest_data.columns:
        fig_kline.add_trace(go.Scatter(
            x=backtest_data["日期"], y=backtest_data[col_name],
            name=col_name, line=dict(color=color, width=1),
        ), row=1, col=1)

# 布林带
for col_name, color, dash in [
    ("BOLL_HIGH", "gray", "dash"),
    ("BOLL_MID", "blue", "solid"),
    ("BOLL_LOW", "gray", "dash"),
]:
    if col_name in backtest_data.columns:
        fig_kline.add_trace(go.Scatter(
            x=backtest_data["日期"], y=backtest_data[col_name],
            name=col_name, line=dict(color=color, width=1, dash=dash),
        ), row=1, col=1)

# 买卖点
for trade in result.trades:
    fig_kline.add_trace(go.Scatter(
        x=[trade.entry_date], y=[trade.entry_price],
        mode="markers",
        marker=dict(symbol="triangle-up", size=12, color="red"),
        name=f"买入 {trade.shares}股",
        showlegend=False,
    ), row=1, col=1)
    fig_kline.add_trace(go.Scatter(
        x=[trade.exit_date], y=[trade.exit_price],
        mode="markers",
        marker=dict(symbol="triangle-down", size=12, color="green"),
        name=f"卖出 {trade.shares}股",
        showlegend=False,
    ), row=1, col=1)

# 成交量
colors = ["red" if c >= o else "green"
          for c, o in zip(backtest_data["收盘"], backtest_data["开盘"])]
fig_kline.add_trace(go.Bar(
    x=backtest_data["日期"], y=backtest_data["成交量"],
    name="成交量", marker_color=colors, opacity=0.6,
), row=2, col=1)

fig_kline.update_layout(
    height=600,
    xaxis_rangeslider_visible=False,
    hovermode="x unified",
    margin=dict(l=20, r=20, t=20, b=20),
    plot_bgcolor="#ffffff",
    paper_bgcolor="#ffffff",
    font=dict(color="#475569"),
)
fig_kline.update_xaxes(showgrid=True, gridcolor="rgba(0,0,0,0.06)")
fig_kline.update_yaxes(showgrid=True, gridcolor="rgba(0,0,0,0.06)")
st.plotly_chart(fig_kline, use_container_width=True)

st.divider()

# ── 交易记录 ──

section_title("交易记录")

if result.trades:
    rows = ""
    for i, t in enumerate(result.trades, 1):
        cls = pnl_class(t.pnl)
        rows += f"""<tr>
<td>{i}</td>
<td style="color:#64748b;font-size:12px">{t.entry_date}</td>
<td>¥{t.entry_price:.2f}</td>
<td style="color:#64748b;font-size:12px">{t.exit_date}</td>
<td>¥{t.exit_price:.2f}</td>
<td>{t.shares}</td>
<td class="{cls}">¥{t.pnl:,.2f}</td>
<td class="{cls}">{(t.exit_price / t.entry_price - 1) * 100:.2f}%</td>
<td style="color:#64748b;font-size:12px">{t.reason}</td>
</tr>"""
    st.markdown(f"""
<table class="pro-table">
<thead><tr>
<th>#</th><th>买入日期</th><th>买入价</th><th>卖出日期</th><th>卖出价</th>
<th>股数</th><th>盈亏</th><th>收益率</th><th>原因</th>
</tr></thead>
<tbody>{rows}</tbody>
</table>""", unsafe_allow_html=True)
else:
    st.markdown('<div class="empty-state">回测期间无交易记录</div>', unsafe_allow_html=True)
