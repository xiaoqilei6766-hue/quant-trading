"""市场总览页面"""

import sys
from pathlib import Path
from datetime import datetime, timedelta

import streamlit as st
import pandas as pd
import plotly.graph_objects as go

sys.path.insert(0, str(Path(__file__).parent.parent))

from core.data_fetcher import DataFetcher
from core.theme import apply_theme, page_header, section_title, kpi_cards

st.set_page_config(page_title="市场总览", page_icon="🌐", layout="wide")
apply_theme()
page_header("市场总览", "实时行情", "badge-blue")

fetcher = DataFetcher()

# ══════════════════════════════════════════════════════════════
# 大盘指数卡片
# ══════════════════════════════════════════════════════════════

section_title("大盘指数")

with st.spinner("正在获取指数行情..."):
    try:
        index_df = fetcher.fetch_index_spot()
    except Exception as e:
        st.error(f"获取指数数据失败: {e}")
        st.stop()

TARGET_INDICES = {
    "上证指数": "sh000001",
    "深证成指": "sz399001",
    "沪深300": "sh000300",
    "创业板指": "sz399006",
}

# ── 自定义 KPI 卡片 ──

def _render_index_cards():
    html = '<div class="kpi-row cols-4">'
    for name, code in TARGET_INDICES.items():
        row = index_df[index_df["代码"] == code]
        if row.empty:
            continue
        row = row.iloc[0]
        price = float(row.get("最新价", 0))
        pct = float(row.get("涨跌幅", 0))
        val = float(row.get("涨跌额", 0))
        d = "up" if pct >= 0 else "down"
        html += f'''
<div class="kpi-card card-{d}">
    <div class="kpi-label">{name}</div>
    <div class="kpi-value">{price:,.2f}</div>
    <div class="kpi-delta delta-{d}">{pct:+.2f}% ({val:+,.2f})</div>
</div>'''
    html += '</div>'
    return html

st.markdown(_render_index_cards(), unsafe_allow_html=True)

st.divider()

# ══════════════════════════════════════════════════════════════
# 指数走势图（K 线 + 均线 + 成交量）
# ══════════════════════════════════════════════════════════════

section_title("指数走势")

col_sel1, col_sel2, _ = st.columns([2, 2, 3])
index_options = list(TARGET_INDICES.keys())
selected_index = col_sel1.selectbox("选择指数", index_options)
period_options = {"近 1 月": 30, "近 3 月": 90, "近 6 月": 180, "近 1 年": 365}
selected_period = col_sel2.selectbox("时间范围", list(period_options.keys()))

days = period_options[selected_period]
end_date = datetime.now().strftime("%Y%m%d")
start_date = (datetime.now() - timedelta(days=days)).strftime("%Y%m%d")
index_code = TARGET_INDICES[selected_index]

with st.spinner(f"正在获取 {selected_index} 走势数据..."):
    try:
        hist_df = fetcher.fetch_index_daily(index_code, start_date, end_date)
    except Exception as e:
        st.warning(f"获取走势数据失败: {e}")
        hist_df = pd.DataFrame()

if not hist_df.empty and "收盘" in hist_df.columns:
    hist_df = hist_df.copy()

    # 计算均线
    hist_df["MA5"] = hist_df["收盘"].rolling(5, min_periods=1).mean()
    hist_df["MA20"] = hist_df["收盘"].rolling(20, min_periods=1).mean()

    # 统计摘要
    last_close = float(hist_df["收盘"].iloc[-1])
    first_close = float(hist_df["收盘"].iloc[0])
    high = float(hist_df["最高"].max())
    low = float(hist_df["最低"].min())
    period_return = (last_close - first_close) / first_close * 100

    d = "up" if period_return >= 0 else "down"
    kpi_cards([
        {"label": "最新收盘", "value": f"{last_close:,.2f}"},
        {"label": "区间最高", "value": f"{high:,.2f}"},
        {"label": "区间最低", "value": f"{low:,.2f}"},
        {"label": "区间涨跌", "value": f"{period_return:+.2f}%", "delta": f"{period_return:+.2f}%", "direction": d},
    ])

    # K 线 + 成交量
    fig_idx = go.Figure()

    # K 线
    fig_idx.add_trace(go.Candlestick(
        x=hist_df["日期"],
        open=hist_df["开盘"],
        high=hist_df["最高"],
        low=hist_df["最低"],
        close=hist_df["收盘"],
        name="K 线",
        increasing_line_color="red",
        decreasing_line_color="green",
        increasing_fillcolor="red",
        decreasing_fillcolor="green",
    ))

    # MA5 / MA20
    fig_idx.add_trace(go.Scatter(
        x=hist_df["日期"], y=hist_df["MA5"],
        name="MA5", line=dict(color="#ff9800", width=1.2),
    ))
    fig_idx.add_trace(go.Scatter(
        x=hist_df["日期"], y=hist_df["MA20"],
        name="MA20", line=dict(color="#9c27b0", width=1.2),
    ))

    fig_idx.update_layout(
        height=420,
        xaxis_rangeslider_visible=False,
        hovermode="x unified",
        margin=dict(l=50, r=20, t=30, b=20),
        plot_bgcolor="#ffffff",
        paper_bgcolor="#ffffff",
        font=dict(color="#475569"),
        yaxis=dict(title="点位", side="right", showgrid=True, gridcolor="rgba(0,0,0,0.06)"),
        xaxis=dict(showgrid=True, gridcolor="rgba(0,0,0,0.06)"),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0,
                    font=dict(color="#475569")),
    )
    st.plotly_chart(fig_idx, use_container_width=True)

st.divider()

# ══════════════════════════════════════════════════════════════
# 行业板块热力图（横向柱状图，A 股红涨绿跌）
# ══════════════════════════════════════════════════════════════

section_title("行业板块热力图")

with st.spinner("正在获取行业板块数据..."):
    try:
        board_df = fetcher.fetch_industry_board()
    except Exception as e:
        st.error(f"获取行业板块数据失败: {e}")
        board_df = pd.DataFrame()

if not board_df.empty:
    board_df = board_df.copy()

    if board_df["涨跌幅"].dtype == object:
        board_df["涨跌幅"] = board_df["涨跌幅"].str.replace("%", "").astype(float)
    else:
        board_df["涨跌幅"] = board_df["涨跌幅"].astype(float)

    # 按涨跌幅排序，取涨幅前 15 + 跌幅前 15
    board_sorted = board_df.sort_values("涨跌幅", ascending=True)
    top_gainers = board_sorted.tail(15).copy()
    top_losers = board_sorted.head(15).copy()

    # ── 涨幅排行（红色柱）──

    col_left, col_right = st.columns(2)

    with col_left:
        st.markdown("##### 🔴 涨幅前 15")
        gainers = top_gainers.sort_values("涨跌幅", ascending=True)
        fig_up = go.Figure(go.Bar(
            x=gainers["涨跌幅"],
            y=gainers["板块"],
            orientation="h",
            marker_color=[
                "#d32f2f" if v >= 3 else "#ef5350" if v >= 1 else "#ef9a9a"
                for v in gainers["涨跌幅"]
            ],
            text=gainers["涨跌幅"].apply(lambda x: f"+{x:.2f}%"),
            textposition="outside",
            textfont=dict(size=11),
            hovertemplate="<b>%{y}</b><br>涨跌幅: %{x:+.2f}%<extra></extra>",
        ))
        fig_up.update_layout(
            height=480,
            margin=dict(l=100, r=60, t=10, b=10),
            plot_bgcolor="#ffffff",
            paper_bgcolor="#ffffff",
            font=dict(color="#475569"),
            xaxis=dict(showgrid=True, gridcolor="rgba(0,0,0,0.06)",
                       title=dict(text="涨跌幅 (%)", font=dict(size=10, color="#475569"))),
            yaxis=dict(autorange="reversed", showgrid=False),
        )
        st.plotly_chart(fig_up, use_container_width=True)

    # ── 跌幅排行（绿色柱）──

    with col_right:
        st.markdown("##### 🟢 跌幅前 15")
        losers = top_losers.sort_values("涨跌幅", ascending=True)
        fig_down = go.Figure(go.Bar(
            x=losers["涨跌幅"],
            y=losers["板块"],
            orientation="h",
            marker_color=[
                "#1b5e20" if v <= -3 else "#43a047" if v <= -1 else "#a5d6a7"
                for v in losers["涨跌幅"]
            ],
            text=losers["涨跌幅"].apply(lambda x: f"{x:.2f}%"),
            textposition="outside",
            textfont=dict(size=11),
            hovertemplate="<b>%{y}</b><br>涨跌幅: %{x:.2f}%<extra></extra>",
        ))
        fig_down.update_layout(
            height=480,
            margin=dict(l=100, r=60, t=10, b=10),
            plot_bgcolor="#ffffff",
            paper_bgcolor="#ffffff",
            font=dict(color="#475569"),
            xaxis=dict(showgrid=True, gridcolor="rgba(0,0,0,0.06)",
                       title=dict(text="涨跌幅 (%)", font=dict(size=10, color="#475569"))),
            yaxis=dict(autorange="reversed"),
        )
        st.plotly_chart(fig_down, use_container_width=True)
