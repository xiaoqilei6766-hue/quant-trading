"""模拟交易页 — 专业交易终端风格（参考东方财富/中信证券）"""

import sys
from pathlib import Path
from datetime import datetime, timedelta

sys.path.insert(0, str(Path(__file__).parent.parent))

import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from config import DEFAULT_CAPITAL
from core.theme import apply_theme, page_header, section_title, pnl_class
from core.data_fetcher import DataFetcher
from core.paper_trader import PaperTrader, is_market_open, market_status_text
from core.risk_manager import RiskConfig
from core.signal_scanner import scan_stock, DETECTORS
from strategies import STRATEGIES

st.set_page_config(page_title="模拟交易", page_icon="💰", layout="wide")
apply_theme()

fetcher = DataFetcher()


# ════════════════════════════════════════════════════════════════
#  HTML 渲染工具函数
# ════════════════════════════════════════════════════════════════


def render_kpi_cards(summary: dict) -> str:
    """渲染 KPI 卡片行（东方财富风格）"""
    total_pnl = summary["总盈亏"]
    total_cls = "card-up" if total_pnl > 0 else ("card-down" if total_pnl < 0 else "")
    total_delta_cls = "delta-up" if total_pnl > 0 else ("delta-down" if total_pnl < 0 else "delta-flat")

    today_pnl = summary["今日盈亏"]
    today_cls = "card-up" if today_pnl > 0 else ("card-down" if today_pnl < 0 else "")
    today_delta_cls = "delta-up" if today_pnl > 0 else ("delta-down" if today_pnl < 0 else "delta-flat")

    return f"""
<div class="kpi-row cols-5">
    <div class="kpi-card">
        <div class="kpi-label">总资产</div>
        <div class="kpi-value">{summary['总资金']:,.2f}</div>
    </div>
    <div class="kpi-card">
        <div class="kpi-label">可用现金</div>
        <div class="kpi-value">{summary['现金']:,.2f}</div>
    </div>
    <div class="kpi-card">
        <div class="kpi-label">持仓市值</div>
        <div class="kpi-value">{summary['持仓市值']:,.2f}</div>
    </div>
    <div class="kpi-card {total_cls}">
        <div class="kpi-label">总盈亏</div>
        <div class="kpi-value">{total_pnl:+,.2f}</div>
        <div class="kpi-delta {total_delta_cls}">{summary['总盈亏%']:+.2f}%</div>
    </div>
    <div class="kpi-card {today_cls}">
        <div class="kpi-label">今日盈亏</div>
        <div class="kpi-value">{today_pnl:+,.2f}</div>
        <div class="kpi-delta {today_delta_cls}">{summary['今日盈亏%']:+.2f}%</div>
    </div>
</div>"""


def render_position_table(details: list, name_map: dict) -> str:
    """渲染持仓明细表"""
    if not details:
        return '<div class="empty-state">当前无持仓</div>'

    rows = ""
    for d in details:
        code = d["代码"]
        name = name_map.get(code, "")
        pnl = d["盈亏"]
        pnl_pct = d["盈亏%"]
        cls = pnl_class(pnl)

        rows += f"""<tr>
<td class="t-code">{code}</td>
<td>{name}</td>
<td>{d['持仓']:,}</td>
<td>{d['成本价']:.2f}</td>
<td>{d['现价']:.2f}</td>
<td>{d['市值']:,.2f}</td>
<td class="{cls}">{pnl:+,.2f}</td>
<td class="{cls}">{pnl_pct:+.2f}%</td>
<td style="color:#64748b;font-size:12px">{d['买入日期']}</td>
</tr>"""

    return f"""
<table class="pro-table">
<thead><tr>
<th>代码</th><th>名称</th><th>持仓</th><th>成本价</th><th>现价</th>
<th>市值</th><th>盈亏</th><th>盈亏%</th><th>买入日期</th>
</tr></thead>
<tbody>{rows}</tbody>
</table>"""


def render_trade_log(log_entries: list) -> str:
    """渲染操作日志"""
    if not log_entries:
        return '<div class="empty-state">暂无操作记录</div>'

    rows = ""
    for entry in reversed(log_entries[-50:]):
        action = entry.get("action", "")
        result = entry.get("result", "")
        ts = entry.get("timestamp", "")[:16]

        action_cls = "badge-buy" if action == "买入" else "badge-sell"
        if result == "成功":
            result_cls = "badge-ok"
        elif result == "拒绝":
            result_cls = "badge-reject"
        else:
            result_cls = "badge-fail"

        rows += f"""<tr>
<td style="color:#64748b;font-size:12px;white-space:nowrap">{ts}</td>
<td><span class="{action_cls}">{action}</span></td>
<td class="t-code">{entry.get('code', '')}</td>
<td>{entry.get('name', '')}</td>
<td>{entry.get('shares', '')}</td>
<td>{entry.get('price', 0):.2f}</td>
<td><span class="{result_cls}">{result}</span></td>
<td style="color:#64748b;font-size:12px">{entry.get('message', '')[:30]}</td>
</tr>"""

    return f"""
<table class="pro-table">
<thead><tr>
<th>时间</th><th>操作</th><th>代码</th><th>名称</th>
<th>股数</th><th>价格</th><th>结果</th><th>说明</th>
</tr></thead>
<tbody>{rows}</tbody>
</table>"""


def render_completed_trades(trades: list) -> str:
    """渲染已完成交易"""
    if not trades:
        return '<div class="empty-state">暂无已完成交易</div>'

    rows = ""
    for t in reversed(trades[-30:]):
        pnl = t.get("pnl", 0)
        cls = pnl_class(pnl)
        rows += f"""<tr>
<td class="t-code">{t.get('code', '')}</td>
<td>{t.get('shares', '')}</td>
<td>{t.get('entry_price', 0):.2f}</td>
<td>{t.get('exit_price', 0):.2f}</td>
<td style="color:#64748b;font-size:12px">{t.get('entry_date', '')}</td>
<td style="color:#64748b;font-size:12px">{t.get('exit_date', '')}</td>
<td class="{cls}">{pnl:+,.2f}</td>
<td style="color:#64748b;font-size:12px">{t.get('reason', '')}</td>
</tr>"""

    return f"""
<table class="pro-table">
<thead><tr>
<th>代码</th><th>股数</th><th>买入价</th><th>卖出价</th>
<th>买入日期</th><th>卖出日期</th><th>盈亏</th><th>原因</th>
</tr></thead>
<tbody>{rows}</tbody>
</table>"""


# ════════════════════════════════════════════════════════════════
#  页面标题
# ════════════════════════════════════════════════════════════════

page_header("模拟交易终端", "模拟盘运行中", "badge")

# ════════════════════════════════════════════════════════════════
#  Sidebar
# ════════════════════════════════════════════════════════════════

with st.sidebar:
    st.header("账户设置")
    initial_capital = st.number_input(
        "初始资金", value=DEFAULT_CAPITAL, min_value=10000.0, step=10000.0, format="%.0f"
    )
    reset_btn = st.button("重置模拟盘", use_container_width=True)

    st.divider()
    st.header("风控参数")
    max_single_pct = st.slider("单票最大仓位", 5, 50, 20, 5, format="%d%%") / 100
    max_positions = st.slider("最大持仓数", 1, 20, 10)
    max_loss_pct = st.slider("日最大亏损", 1, 20, 5, 1, format="%d%%") / 100

    st.divider()
    st.header("手动交易")
    trade_code = st.text_input("股票代码", placeholder="如 000001")
    trade_shares = st.number_input("股数（100 的整数倍）", value=100, min_value=100, step=100)
    col_buy, col_sell = st.columns(2)
    with col_buy:
        buy_btn = st.button("买入", use_container_width=True, type="primary")
    with col_sell:
        sell_btn = st.button("卖出", use_container_width=True)

    st.divider()
    st.header("信号自动交易")
    auto_strategy = st.selectbox("策略", list(STRATEGIES.keys()))
    auto_scan_size = st.selectbox("扫描范围", [50, 100, 200], index=1)
    auto_execute = st.button("扫描并执行", use_container_width=True)

    st.divider()
    refresh_btn = st.button("刷新行情", use_container_width=True)

# ════════════════════════════════════════════════════════════════
#  初始化 Trader
# ════════════════════════════════════════════════════════════════

risk_config = RiskConfig(
    max_single_position_pct=max_single_pct,
    max_total_positions=max_positions,
    daily_max_loss_pct=max_loss_pct,
)
trader = PaperTrader(risk_config=risk_config)

# ── 处理重置 ──

if reset_btn:
    trader.reset(initial_capital)
    st.rerun()

# ── 获取行情 ──


@st.cache_data(ttl=300)
def get_stock_list():
    return fetcher.fetch_stock_list()


# ── 处理手动买卖 ──

if buy_btn or sell_btn:
    if not trade_code:
        st.warning("请输入股票代码")
        st.stop()

    try:
        stock_df = get_stock_list()
        row = stock_df[stock_df["代码"] == trade_code]
        if row.empty:
            st.error(f"找不到股票 {trade_code}")
            st.stop()

        row = row.iloc[0]
        price = float(row.get("最新价", 0))
        name = str(row.get("名称", ""))

        if price <= 0:
            st.error(f"无法获取 {name} 的最新价格")
            st.stop()

        prev_close = None
        for col in ["昨收", "昨日收盘"]:
            if col in row.index:
                try:
                    v = float(row[col])
                    if v > 0:
                        prev_close = v
                        break
                except (ValueError, TypeError):
                    pass
        if prev_close is None:
            try:
                change = float(row.get("涨跌幅", 0))
                if change != -100:
                    prev_close = price / (1 + change / 100)
            except (ValueError, TypeError):
                pass

        if buy_btn:
            ok, msg = trader.buy(
                trade_code, trade_shares, price,
                prev_close=prev_close, stock_name=name,
            )
        else:
            ok, msg = trader.sell(
                trade_code, trade_shares, price,
                prev_close=prev_close, stock_name=name,
            )

        if ok:
            st.success(msg)
        else:
            st.error(msg)

    except Exception as e:
        st.error(f"操作失败: {e}")

# ── 处理自动交易 ──

if auto_execute:
    with st.spinner("正在扫描信号..."):
        try:
            stock_df = get_stock_list()

            for col in ["最新价", "涨跌幅", "成交额"]:
                stock_df[col] = pd.to_numeric(stock_df[col], errors="coerce")

            mask = (
                (stock_df["最新价"] > 3)
                & (stock_df["成交额"] > 0)
                & (~stock_df["名称"].str.contains("ST", na=False))
            )
            universe = stock_df[mask].nlargest(auto_scan_size, "成交额")

            codes = universe["代码"].tolist()
            end_date = datetime.now().strftime("%Y%m%d")
            start_date = (datetime.now() - timedelta(days=120)).strftime("%Y%m%d")

            progress_bar = st.progress(0)
            progress_text = st.empty()

            def on_progress(current, total):
                progress_bar.progress(current / total)
                progress_text.text(f"获取日线数据: {current}/{total}")

            batch_data = fetcher.fetch_stock_daily_batch(
                codes, start_date, end_date, progress_callback=on_progress
            )
            progress_bar.empty()
            progress_text.empty()

            signals = []
            for code, daily in batch_data.items():
                if len(daily) < 30:
                    continue
                result = scan_stock(daily, auto_strategy)
                if result:
                    stock_info = universe[universe["代码"] == code]
                    if not stock_info.empty:
                        info = stock_info.iloc[0]
                        signals.append({
                            "代码": code,
                            "名称": str(info.get("名称", "")),
                            "最新价": float(info.get("最新价", 0)),
                            "涨跌幅": float(info.get("涨跌幅", 0)),
                            "信号类型": result["type"],
                            "信号原因": result.get("reason", ""),
                            "信号强度": result.get("strength", "中"),
                        })

            if not signals:
                st.info(f"使用 {auto_strategy} 策略扫描 {len(batch_data)} 只股票，未发现信号")
            else:
                st.write(f"发现 **{len(signals)}** 个信号，正在执行交易...")
                results = trader.auto_trade_from_signals(signals, stock_df)
                if results:
                    results_df = pd.DataFrame(results)
                    st.dataframe(results_df, use_container_width=True, hide_index=True)

        except Exception as e:
            st.error(f"自动交易失败: {e}")

# ── 处理刷新 ──

if refresh_btn:
    try:
        stock_df = get_stock_list()
        trader.refresh_prices(stock_df)
        st.rerun()
    except Exception as e:
        st.error(f"刷新失败: {e}")

# ── 自动刷新行情 ──

if not refresh_btn and not buy_btn and not sell_btn and not auto_execute and not reset_btn:
    try:
        if trader.portfolio.positions:
            stock_df = get_stock_list()
            current_prices = trader.refresh_prices(stock_df)
        else:
            current_prices = {}
    except Exception:
        current_prices = {}
else:
    current_prices = {}
    try:
        if trader.portfolio.positions:
            stock_df = get_stock_list()
            current_prices = {
                code: float(
                    stock_df[stock_df["代码"] == code].iloc[0].get("最新价", pos["avg_cost"])
                )
                for code, pos in trader.portfolio.positions.items()
                if not stock_df[stock_df["代码"] == code].empty
            }
    except Exception:
        pass

# ════════════════════════════════════════════════════════════════
#  ① KPI 卡片
# ════════════════════════════════════════════════════════════════

# 交易状态提示
if not is_market_open():
    st.info(f"⏸ {market_status_text()}，交易将被拦截（休市期间数据为上次收盘价）")

summary = trader.get_summary(current_prices)
st.markdown(render_kpi_cards(summary), unsafe_allow_html=True)

# ════════════════════════════════════════════════════════════════
#  ② 持仓明细
# ════════════════════════════════════════════════════════════════

section_title("持仓明细")

position_details = trader.get_position_details(current_prices)

# 构建名称映射
name_map = {}
try:
    stock_df = get_stock_list()
    name_map = dict(zip(stock_df["代码"], stock_df["名称"]))
except Exception:
    pass

st.markdown(render_position_table(position_details, name_map), unsafe_allow_html=True)

# ════════════════════════════════════════════════════════════════
#  ③ 操作记录（标签页）
# ════════════════════════════════════════════════════════════════

section_title("交易记录")

tab_log, tab_trades = st.tabs(["操作日志", "已完成交易"])

with tab_log:
    st.markdown(render_trade_log(trader.trade_log), unsafe_allow_html=True)

with tab_trades:
    st.markdown(render_completed_trades(trader.portfolio.trades), unsafe_allow_html=True)

# ════════════════════════════════════════════════════════════════
#  ④ 权益曲线
# ════════════════════════════════════════════════════════════════

section_title("权益曲线")

if trader.equity_curve:
    eq_df = pd.DataFrame(trader.equity_curve)
    eq_df["date"] = pd.to_datetime(eq_df["date"])

    # 暗色主题 Plotly 图表
    fig = make_subplots(
        rows=2, cols=1,
        shared_xaxes=True,
        vertical_spacing=0.06,
        row_heights=[0.7, 0.3],
    )

    # 权益曲线（渐变填充）
    fig.add_trace(
        go.Scatter(
            x=eq_df["date"], y=eq_df["total_value"],
            name="总资产", mode="lines",
            line=dict(color="#3b82f6", width=2.5),
            fill="tozeroy",
            fillcolor="rgba(59,130,246,0.08)",
        ),
        row=1, col=1,
    )

    # 初始资金基准线
    fig.add_hline(
        y=trader.portfolio.initial_capital,
        line_dash="dash", line_color="#475569", opacity=0.6,
        annotation_text="初始资金",
        annotation_font_color="#64748b",
        annotation_font_size=11,
        row=1, col=1,
    )

    # 每日盈亏柱状图
    bar_colors = ["#ef4444" if v >= 0 else "#22c55e" for v in eq_df["daily_pnl"]]
    fig.add_trace(
        go.Bar(
            x=eq_df["date"], y=eq_df["daily_pnl"],
            name="每日盈亏",
            marker_color=bar_colors,
            marker_line_width=0,
            opacity=0.85,
        ),
        row=2, col=1,
    )

    fig.update_layout(
        height=520,
        hovermode="x unified",
        plot_bgcolor="#ffffff",
        paper_bgcolor="#ffffff",
        font=dict(color="#475569", family="-apple-system, PingFang SC, sans-serif"),
        legend=dict(
            orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0,
            font=dict(color="#475569", size=12),
        ),
        margin=dict(l=50, r=20, t=30, b=30),
    )
    fig.update_xaxes(
        showgrid=True, gridcolor="rgba(0,0,0,0.06)",
        zeroline=False, showline=False,
    )
    fig.update_yaxes(
        showgrid=True, gridcolor="rgba(0,0,0,0.06)",
        zeroline=False, showline=False,
        title_text="总资产", row=1, col=1,
    )
    fig.update_yaxes(
        showgrid=True, gridcolor="rgba(0,0,0,0.06)",
        zeroline=False, showline=False,
        title_text="日盈亏", row=2, col=1,
    )

    st.plotly_chart(fig, use_container_width=True)

    # 权益统计卡片
    values = eq_df["total_value"].tolist()
    max_val = max(values)
    min_val = min(values)

    cummax = eq_df["total_value"].cummax()
    drawdown = (eq_df["total_value"] - cummax) / cummax
    max_dd = drawdown.min() * 100
    cum_return = (values[-1] - values[0]) / values[0] * 100

    cum_cls = pnl_class(cum_return)
    dd_cls = pnl_class(max_dd)

    st.markdown(f"""
<div class="stat-row">
    <div class="stat-item">
        <div class="stat-label">累计收益</div>
        <div class="stat-value {cum_cls}">{cum_return:+.2f}%</div>
    </div>
    <div class="stat-item">
        <div class="stat-label">最高净值</div>
        <div class="stat-value">{max_val:,.2f}</div>
    </div>
    <div class="stat-item">
        <div class="stat-label">最低净值</div>
        <div class="stat-value">{min_val:,.2f}</div>
    </div>
    <div class="stat-item">
        <div class="stat-label">最大回撤</div>
        <div class="stat-value {dd_cls}">{max_dd:.2f}%</div>
    </div>
</div>
""", unsafe_allow_html=True)

else:
    st.markdown(
        '<div class="empty-state">暂无权益记录，点击「刷新行情」记录首个快照</div>',
        unsafe_allow_html=True,
    )

# ── Footer ──
st.markdown("<br>", unsafe_allow_html=True)
st.caption(f"数据存储: data/paper_portfolio.json | 创建于 {trader.created_at}")
