"""个股分析页面"""

import sys
from pathlib import Path

import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

sys.path.insert(0, str(Path(__file__).parent.parent))

from core.data_fetcher import DataFetcher
from core.indicators import add_ma, add_ema, add_macd, add_rsi, add_bollinger, add_kdj
from config import DEFAULT_START_DATE, DEFAULT_END_DATE
from core.theme import apply_theme, page_header, section_title, kpi_cards, pnl_class

st.set_page_config(page_title="个股分析", page_icon="🔍", layout="wide")
apply_theme()
page_header("个股分析", "技术分析", "badge-blue")

# ── 侧边栏参数 ──

st.sidebar.header("分析参数")

stock_code = st.sidebar.text_input("股票代码", value="000001", help="6 位 A 股代码")

col1, col2 = st.sidebar.columns(2)
start_date = col1.text_input("开始日期", value=DEFAULT_START_DATE, help="YYYYMMDD")
end_date = col2.text_input("结束日期", value=DEFAULT_END_DATE, help="YYYYMMDD")

st.sidebar.divider()
st.sidebar.subheader("技术指标")

ind_ma = st.sidebar.checkbox("均线 MA", value=True)
ind_ema = st.sidebar.checkbox("EMA", value=False)
ind_boll = st.sidebar.checkbox("布林带 BOLL", value=False)
ind_macd = st.sidebar.checkbox("MACD", value=True)
ind_rsi = st.sidebar.checkbox("RSI", value=False)
ind_kdj = st.sidebar.checkbox("KDJ", value=False)

load_data = st.sidebar.button("🔍 加载分析", type="primary", use_container_width=True)

# ── 主区域 ──

if not load_data:
    st.info("👈 在左侧输入股票代码后点击「加载分析」")
    st.stop()

# 获取数据
fetcher = DataFetcher()

with st.spinner("正在获取行情数据..."):
    try:
        data = fetcher.fetch_stock_daily(stock_code, start_date, end_date)
    except Exception as e:
        st.error(f"数据获取失败: {e}")
        st.stop()

if data.empty:
    st.warning("未获取到数据，请检查股票代码和日期范围")
    st.stop()

# ── 基本面信息 ──

section_title(f"基本面信息 — {stock_code}")

# 从实时行情获取基本面数据
try:
    stock_list = fetcher.fetch_stock_list()
    stock_info = stock_list[stock_list["代码"] == stock_code]
    if not stock_info.empty:
        info = stock_info.iloc[0]
        pe_val = info.get("市盈率-动态", None)
        pb_val = info.get("市净率", None)
        mv = info.get("总市值", 0)
        kpi_cards([
            {"label": "名称", "value": info.get("名称", "—")},
            {"label": "最新价", "value": f"¥{info.get('最新价', 0):.2f}"},
            {"label": "市盈率(动)", "value": f"{pe_val:.2f}" if pd.notna(pe_val) and pe_val else "—"},
            {"label": "市净率", "value": f"{pb_val:.2f}" if pd.notna(pb_val) and pb_val else "—"},
            {"label": "总市值", "value": f"{mv / 1e8:,.0f} 亿" if mv and mv > 0 else "—"},
        ])
    else:
        st.caption("未找到该股票的实时基本面数据")
except Exception:
    st.caption("基本面数据获取失败，仅展示技术分析")

st.divider()

# ── 添加技术指标 ──

data = data.copy()

if ind_ma:
    data = add_ma(data, (5, 10, 20, 60))
if ind_ema:
    data = add_ema(data, (12, 26))
if ind_boll:
    data = add_bollinger(data)
if ind_macd:
    data = add_macd(data)
if ind_rsi:
    data = add_rsi(data)
if ind_kdj:
    data = add_kdj(data)

# ── 计算副图数量 ──

sub_indicators = []
if ind_macd:
    sub_indicators.append("MACD")
if ind_rsi:
    sub_indicators.append("RSI")
if ind_kdj:
    sub_indicators.append("KDJ")

n_rows = 2 + len(sub_indicators)  # K线 + 成交量 + 各副指标
row_heights = [0.45, 0.15] + [0.4 / len(sub_indicators)] * len(sub_indicators) if sub_indicators else [0.7, 0.3]

fig = make_subplots(
    rows=n_rows, cols=1, shared_xaxes=True,
    vertical_spacing=0.03, row_heights=row_heights,
)

# ── K 线 ──

fig.add_trace(go.Candlestick(
    x=data["日期"],
    open=data["开盘"],
    high=data["最高"],
    low=data["最低"],
    close=data["收盘"],
    name="K 线",
    increasing_line_color="red",
    decreasing_line_color="green",
), row=1, col=1)

# MA 均线
if ind_ma:
    ma_colors = {"MA_5": "orange", "MA_10": "blue", "MA_20": "purple", "MA_60": "brown"}
    for col_name, color in ma_colors.items():
        if col_name in data.columns:
            fig.add_trace(go.Scatter(
                x=data["日期"], y=data[col_name],
                name=col_name, line=dict(color=color, width=1),
            ), row=1, col=1)

# EMA
if ind_ema:
    for col_name, color in [("EMA_12", "teal"), ("EMA_26", "magenta")]:
        if col_name in data.columns:
            fig.add_trace(go.Scatter(
                x=data["日期"], y=data[col_name],
                name=col_name, line=dict(color=color, width=1, dash="dot"),
            ), row=1, col=1)

# 布林带
if ind_boll:
    for col_name, color, dash in [
        ("BOLL_HIGH", "gray", "dash"),
        ("BOLL_MID", "blue", "solid"),
        ("BOLL_LOW", "gray", "dash"),
    ]:
        if col_name in data.columns:
            fig.add_trace(go.Scatter(
                x=data["日期"], y=data[col_name],
                name=col_name, line=dict(color=color, width=1, dash=dash),
            ), row=1, col=1)

# ── 成交量 ──

colors = ["red" if c >= o else "green"
          for c, o in zip(data["收盘"], data["开盘"])]
fig.add_trace(go.Bar(
    x=data["日期"], y=data["成交量"],
    name="成交量", marker_color=colors, opacity=0.6,
), row=2, col=1)

# ── 副指标 ──

current_row = 3

if ind_macd and "MACD_DIF" in data.columns:
    fig.add_trace(go.Scatter(
        x=data["日期"], y=data["MACD_DIF"],
        name="DIF", line=dict(color="orange", width=1),
    ), row=current_row, col=1)
    fig.add_trace(go.Scatter(
        x=data["日期"], y=data["MACD_DEA"],
        name="DEA", line=dict(color="blue", width=1),
    ), row=current_row, col=1)
    macd_colors = ["red" if v >= 0 else "green" for v in data["MACD"]]
    fig.add_trace(go.Bar(
        x=data["日期"], y=data["MACD"],
        name="MACD柱", marker_color=macd_colors, opacity=0.7,
    ), row=current_row, col=1)
    current_row += 1

if ind_rsi and "RSI_14" in data.columns:
    fig.add_trace(go.Scatter(
        x=data["日期"], y=data["RSI_14"],
        name="RSI(14)", line=dict(color="purple", width=1.5),
    ), row=current_row, col=1)
    fig.add_hline(y=70, line_dash="dash", line_color="red", opacity=0.5,
                  annotation_text="超买70", row=current_row, col=1)
    fig.add_hline(y=30, line_dash="dash", line_color="green", opacity=0.5,
                  annotation_text="超卖30", row=current_row, col=1)
    current_row += 1

if ind_kdj and "KDJ_K" in data.columns:
    fig.add_trace(go.Scatter(
        x=data["日期"], y=data["KDJ_K"],
        name="K", line=dict(color="orange", width=1),
    ), row=current_row, col=1)
    fig.add_trace(go.Scatter(
        x=data["日期"], y=data["KDJ_D"],
        name="D", line=dict(color="blue", width=1),
    ), row=current_row, col=1)
    fig.add_trace(go.Scatter(
        x=data["日期"], y=data["KDJ_J"],
        name="J", line=dict(color="purple", width=1, dash="dot"),
    ), row=current_row, col=1)
    fig.add_hline(y=80, line_dash="dash", line_color="red", opacity=0.4, row=current_row, col=1)
    fig.add_hline(y=20, line_dash="dash", line_color="green", opacity=0.4, row=current_row, col=1)

fig.update_layout(
    height=200 + n_rows * 200,
    xaxis_rangeslider_visible=False,
    hovermode="x unified",
    margin=dict(l=20, r=20, t=30, b=20),
    plot_bgcolor="#ffffff",
    paper_bgcolor="#ffffff",
    font=dict(color="#475569"),
)
fig.update_xaxes(showgrid=True, gridcolor="rgba(0,0,0,0.06)")
fig.update_yaxes(showgrid=True, gridcolor="rgba(0,0,0,0.06)")
st.plotly_chart(fig, use_container_width=True)

st.divider()

# ── 行情数据表 ──

with st.expander("📊 查看原始数据"):
    display_cols = ["日期", "开盘", "最高", "最低", "收盘", "成交量"]
    if ind_ma:
        display_cols += [c for c in data.columns if c.startswith("MA_")]
    if ind_macd:
        display_cols += ["MACD_DIF", "MACD_DEA", "MACD"]
    if ind_rsi:
        display_cols += ["RSI_14"]
    if ind_kdj:
        display_cols += ["KDJ_K", "KDJ_D", "KDJ_J"]
    display_cols = [c for c in display_cols if c in data.columns]
    st.dataframe(data[display_cols].tail(50), use_container_width=True, hide_index=True)
