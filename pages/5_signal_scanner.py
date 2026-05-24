"""信号扫描页面 — 全市场策略扫描，输出买卖信号"""

import sys
from pathlib import Path
from datetime import datetime, timedelta
from io import BytesIO

import streamlit as st
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent.parent))

from core.data_fetcher import DataFetcher
from core.signal_scanner import scan_stock, DETECTORS
from strategies import STRATEGIES
from core.theme import apply_theme, page_header, section_title, kpi_cards, pnl_class

st.set_page_config(page_title="信号扫描", page_icon="📡", layout="wide")
apply_theme()
page_header("信号扫描器", "全市场扫描", "badge-blue")

fetcher = DataFetcher()

# ══════════════════════════════════════════════════════════════
# 侧边栏
# ══════════════════════════════════════════════════════════════

with st.sidebar:
    st.header("🎯 扫描设置")

    strategy_name = st.selectbox("选择策略", list(STRATEGIES.keys()))
    scan_size = st.selectbox(
        "扫描范围",
        ["成交额 Top 50", "成交额 Top 100", "成交额 Top 200", "成交额 Top 500"],
        index=1,
    )
    top_n = {"成交额 Top 50": 50, "成交额 Top 100": 100,
             "成交额 Top 200": 200, "成交额 Top 500": 500}[scan_size]

    exclude_st = st.checkbox("排除 ST 股票", value=True)
    min_price = st.number_input("最低股价", 0.0, 100.0, 3.0, step=1.0)

    run_scan = st.button("🔍 开始扫描", type="primary", use_container_width=True)

# ══════════════════════════════════════════════════════════════
# 执行扫描
# ══════════════════════════════════════════════════════════════

if run_scan:
    # 获取全量行情
    with st.spinner("正在获取全量股票行情..."):
        try:
            stock_df = fetcher.fetch_stock_list()
        except Exception as e:
            st.error(f"获取股票列表失败: {e}")
            st.stop()

    df = stock_df.copy()

    for col in ["最新价", "涨跌幅", "成交额"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    # 基础过滤
    mask = pd.Series(True, index=df.index)
    if "最新价" in df.columns:
        mask &= df["最新价"] >= min_price
    if "成交额" in df.columns:
        mask &= df["成交额"] > 0
    if exclude_st and "名称" in df.columns:
        mask &= ~df["名称"].str.contains("ST", na=False)

    filtered = df[mask].copy()

    # 取成交额 Top N
    if "成交额" in filtered.columns:
        universe = filtered.nlargest(top_n, "成交额")
    else:
        universe = filtered.head(top_n)

    st.info(f"📊 扫描范围：**{len(universe)}** 只股票 | 策略：**{strategy_name}**")

    # 获取日线数据
    end_date = datetime.now().strftime("%Y%m%d")
    start_date = (datetime.now() - timedelta(days=120)).strftime("%Y%m%d")

    codes = universe["代码"].tolist()
    progress_bar = st.progress(0, text="正在获取日线数据...")

    def on_progress(current, total):
        pct = current / total
        progress_bar.progress(pct, text=f"获取日线数据 {current}/{total}")

    batch_data = fetcher.fetch_stock_daily_batch(
        codes, start_date, end_date, progress_callback=on_progress
    )
    progress_bar.empty()

    st.info(f"📈 成功获取 **{len(batch_data)}** 只股票的日线数据，正在分析信号...")

    # 扫描信号
    signals = []
    scan_progress = st.progress(0, text="正在扫描信号...")
    total = len(batch_data)

    for i, (code, daily) in enumerate(batch_data.items()):
        signal = scan_stock(daily, strategy_name)
        if signal:
            # 查找股票信息
            stock_info = universe[universe["代码"] == code]
            if not stock_info.empty:
                info = stock_info.iloc[0]
                signals.append({
                    "代码": code,
                    "名称": info.get("名称", ""),
                    "最新价": info.get("最新价", 0),
                    "涨跌幅": info.get("涨跌幅", 0),
                    "信号类型": signal["type"],
                    "信号原因": signal["reason"],
                    "信号强度": signal["strength"],
                })
        scan_progress.progress((i + 1) / total, text=f"扫描信号 {i + 1}/{total}")

    scan_progress.empty()

    # ══════════════════════════════════════════════════════════
    # 展示结果
    # ══════════════════════════════════════════════════════════

    st.divider()

    if not signals:
        st.warning("当前未检测到任何信号。")
        st.stop()

    signal_df = pd.DataFrame(signals)
    buy_signals = signal_df[signal_df["信号类型"] == "买入"].copy()
    sell_signals = signal_df[signal_df["信号类型"] == "卖出"].copy()

    # 统计摘要
    kpi_cards([
        {"label": "买入信号", "value": f"{len(buy_signals)} 只", "direction": "up"},
        {"label": "卖出信号", "value": f"{len(sell_signals)} 只", "direction": "down"},
        {"label": "总信号", "value": f"{len(signals)} 只"},
    ])

    def _render_signal_table(df, title):
        if df.empty:
            return ""
        rows = ""
        for _, row in df.iterrows():
            pct = float(row.get("涨跌幅", 0))
            cls = pnl_class(pct)
            rows += f"""<tr>
<td class="t-code">{row.get('代码', '')}</td>
<td>{row.get('名称', '')}</td>
<td>{row.get('最新价', 0):.2f}</td>
<td class="{cls}">{pct:+.2f}%</td>
<td>{row.get('信号原因', '')}</td>
<td>{row.get('信号强度', '')}</td>
</tr>"""
        section_title(title)
        st.markdown(f"""
<table class="pro-table">
<thead><tr>
<th>代码</th><th>名称</th><th>最新价</th><th>涨跌幅</th><th>信号原因</th><th>强度</th>
</tr></thead>
<tbody>{rows}</tbody>
</table>""", unsafe_allow_html=True)

    _render_signal_table(buy_signals, "买入信号")
    _render_signal_table(sell_signals, "卖出信号")

    # 导出
    section_title("导出")
    buf = BytesIO()
    signal_df.to_excel(buf, index=False, sheet_name="信号扫描结果")
    st.download_button(
        label="📥 下载 Excel",
        data=buf.getvalue(),
        file_name=f"信号扫描_{strategy_name}_{datetime.now().strftime('%Y%m%d_%H%M')}.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
