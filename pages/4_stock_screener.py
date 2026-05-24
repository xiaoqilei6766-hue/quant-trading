"""选股器页面 — 基本面 + 技术面筛选，多因子打分"""

import sys
from pathlib import Path
from datetime import datetime, timedelta
from io import BytesIO

import streamlit as st
import pandas as pd
import plotly.express as px

sys.path.insert(0, str(Path(__file__).parent.parent))

from core.data_fetcher import DataFetcher
from core.factor_model import compute_roe, compute_momentum, compute_factor_scores
from core import indicators
from core.theme import apply_theme, page_header, section_title

st.set_page_config(page_title="选股器", page_icon="🔍", layout="wide")
apply_theme()
page_header("智能选股器", "多因子筛选", "badge-blue")

fetcher = DataFetcher()

# ══════════════════════════════════════════════════════════════
# 侧边栏：筛选条件
# ══════════════════════════════════════════════════════════════

with st.sidebar:
    st.header("📋 筛选条件")

    st.subheader("基本面筛选")
    pe_range = st.slider("市盈率 (PE)", 0.0, 100.0, (0.0, 50.0), step=1.0)
    pb_range = st.slider("市净率 (PB)", 0.0, 20.0, (0.0, 10.0), step=0.5)
    min_market_cap = st.number_input("最低市值（亿元）", 0, 10000, 20, step=10)
    price_range = st.slider("价格范围", 0.0, 500.0, (3.0, 200.0), step=1.0)
    exclude_st = st.checkbox("排除 ST 股票", value=True)
    min_turnover = st.number_input("最低日成交额（万元）", 0, 100000, 5000, step=1000)

    st.subheader("技术面筛选")
    filter_rsi_oversold = st.checkbox("RSI 超卖 (< 30)", value=False)
    filter_ma_bull = st.checkbox("均线多头排列 (MA5>MA10>MA20)", value=False)
    filter_macd_golden = st.checkbox("MACD 金叉", value=False)
    filter_above_ma20 = st.checkbox("价格站上 MA20", value=False)

    st.subheader("因子权重")
    w_value = st.slider("价值 (PE)", 0.0, 1.0, 0.25, step=0.05)
    w_quality = st.slider("质量 (ROE)", 0.0, 1.0, 0.25, step=0.05)
    w_momentum = st.slider("动量", 0.0, 1.0, 0.25, step=0.05)
    w_valuation = st.slider("估值 (PB)", 0.0, 1.0, 0.25, step=0.05)

    max_scan = st.slider("技术面扫描数量上限", 50, 500, 200, step=50)

    run_screen = st.button("🚀 开始筛选", type="primary", use_container_width=True)

# ══════════════════════════════════════════════════════════════
# Stage 1: 基本面筛选（实时数据）
# ══════════════════════════════════════════════════════════════

if run_screen:
    # 获取全量股票列表
    with st.spinner("正在获取全量股票行情..."):
        try:
            stock_df = fetcher.fetch_stock_list()
        except Exception as e:
            st.error(f"获取股票列表失败: {e}")
            st.stop()

    df = stock_df.copy()

    # 转数值类型
    for col in ["最新价", "涨跌幅", "市盈率-动态", "市净率", "总市值", "成交额"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    # 基本面筛选
    mask = pd.Series(True, index=df.index)

    # PE 筛选
    if "市盈率-动态" in df.columns:
        mask &= (df["市盈率-动态"] >= pe_range[0]) & (df["市盈率-动态"] <= pe_range[1])

    # PB 筛选
    if "市净率" in df.columns:
        mask &= (df["市净率"] >= pb_range[0]) & (df["市净率"] <= pb_range[1])

    # 市值筛选（总市值单位是元，转亿）
    if "总市值" in df.columns:
        mask &= df["总市值"] >= min_market_cap * 1e8

    # 价格筛选
    if "最新价" in df.columns:
        mask &= (df["最新价"] >= price_range[0]) & (df["最新价"] <= price_range[1])
        mask &= df["最新价"] > 0

    # 排除 ST
    if exclude_st and "名称" in df.columns:
        mask &= ~df["名称"].str.contains("ST", na=False)

    # 成交额筛选（单位元→万元）
    if "成交额" in df.columns:
        mask &= df["成交额"] >= min_turnover * 1e4

    filtered = df[mask].copy()

    st.info(f"📊 基本面筛选结果：**{len(filtered)}** 只股票（全市场 {len(df)} 只）")

    if filtered.empty:
        st.warning("筛选条件过严，无股票满足基本面条件。请放宽参数。")
        st.stop()

    # 取成交额 Top N 进入技术面分析
    if "成交额" in filtered.columns:
        filtered = filtered.nlargest(max_scan, "成交额")

    # 计算 ROE
    filtered = compute_roe(filtered)

    # ══════════════════════════════════════════════════════════
    # Stage 2: 技术面筛选（需获取日线数据）
    # ══════════════════════════════════════════════════════════

    has_tech_filter = filter_rsi_oversold or filter_ma_bull or filter_macd_golden or filter_above_ma20

    end_date = datetime.now().strftime("%Y%m%d")
    start_date = (datetime.now() - timedelta(days=90)).strftime("%Y%m%d")

    codes = filtered["代码"].tolist()
    tech_results = {}  # code -> {指标数据}

    if has_tech_filter or True:  # 始终获取日线以计算动量
        progress_bar = st.progress(0, text="正在获取日线数据...")
        status_text = st.empty()

        def on_progress(current, total):
            pct = current / total
            progress_bar.progress(pct, text=f"获取日线数据 {current}/{total}")
            if current % 20 == 0 or current == total:
                status_text.caption(f"已获取 {current}/{total} 只股票")

        batch_data = fetcher.fetch_stock_daily_batch(
            codes, start_date, end_date, progress_callback=on_progress
        )
        progress_bar.empty()
        status_text.empty()

        st.info(f"📈 成功获取 **{len(batch_data)}** 只股票的日线数据")

        # 计算技术指标并筛选
        tech_pass_codes = []
        for code, daily in batch_data.items():
            if len(daily) < 25:
                continue

            daily_ind = daily.copy()
            daily_ind = indicators.add_ma(daily_ind, (5, 10, 20))
            daily_ind = indicators.add_rsi(daily_ind, 14)
            daily_ind = indicators.add_macd(daily_ind)

            i = len(daily_ind) - 1
            row = daily_ind.iloc[i]
            prev = daily_ind.iloc[i - 1] if i > 0 else None

            # 动量
            momentum = compute_momentum(daily)

            # 技术面检查
            tech_info = {
                "RSI": row.get("RSI_14"),
                "MA5": row.get("MA_5"),
                "MA10": row.get("MA_10"),
                "MA20": row.get("MA_20"),
                "DIF": row.get("MACD_DIF"),
                "DEA": row.get("MACD_DEA"),
                "动量": momentum,
            }

            pass_filter = True

            if filter_rsi_oversold:
                rsi = tech_info.get("RSI")
                if rsi is None or rsi >= 30:
                    pass_filter = False

            if filter_ma_bull:
                ma5 = tech_info.get("MA5")
                ma10 = tech_info.get("MA10")
                ma20 = tech_info.get("MA20")
                if None in (ma5, ma10, ma20) or not (ma5 > ma10 > ma20):
                    pass_filter = False

            if filter_macd_golden and prev is not None:
                dif = tech_info.get("DIF")
                dea = tech_info.get("DEA")
                prev_dif = prev.get("MACD_DIF")
                prev_dea = prev.get("MACD_DEA")
                if None in (dif, dea, prev_dif, prev_dea):
                    pass_filter = False
                elif not (prev_dif <= prev_dea and dif > dea):
                    pass_filter = False

            if filter_above_ma20:
                close = float(row.get("收盘", 0))
                ma20 = tech_info.get("MA20")
                if ma20 is None or close <= ma20:
                    pass_filter = False

            if pass_filter:
                tech_pass_codes.append(code)
                tech_results[code] = tech_info

        if has_tech_filter:
            filtered = filtered[filtered["代码"].isin(tech_pass_codes)].copy()
            st.info(f"🔧 技术面筛选后：**{len(filtered)}** 只股票")
        else:
            # 没有技术筛选条件，填充所有技术数据
            for code in codes:
                if code in batch_data and code not in tech_results:
                    daily = batch_data[code]
                    if len(daily) >= 25:
                        daily_ind = indicators.add_ma(daily.copy(), (5, 10, 20))
                        daily_ind = indicators.add_rsi(daily_ind, 14)
                        daily_ind = indicators.add_macd(daily_ind)
                        row = daily_ind.iloc[-1]
                        tech_results[code] = {
                            "RSI": row.get("RSI_14"),
                            "MA5": row.get("MA_5"),
                            "MA20": row.get("MA_20"),
                            "动量": compute_momentum(daily),
                        }

    # ══════════════════════════════════════════════════════════
    # 多因子打分
    # ══════════════════════════════════════════════════════════

    # 填充动量数据
    for idx, row in filtered.iterrows():
        code = row.get("代码")
        if code in tech_results and tech_results[code].get("动量") is not None:
            filtered.at[idx, "动量"] = tech_results[code]["动量"]

    weights = {
        "价值": w_value, "质量": w_quality,
        "动量": w_momentum, "估值": w_valuation,
    }
    scored = compute_factor_scores(filtered, weights)
    scored = scored.sort_values("综合得分", ascending=False)

    # ══════════════════════════════════════════════════════════
    # 展示结果
    # ══════════════════════════════════════════════════════════

    st.divider()
    section_title(f"筛选结果（{len(scored)} 只）")

    # 准备展示列
    display_cols = ["代码", "名称", "最新价", "涨跌幅", "市盈率-动态", "市净率"]
    if "ROE" in scored.columns:
        display_cols.append("ROE")
    if "动量" in scored.columns:
        display_cols.append("动量")
    display_cols += ["价值得分", "质量得分", "动量得分", "估值得分", "综合得分"]

    display_cols = [c for c in display_cols if c in scored.columns]
    display_df = scored[display_cols].copy()

    # 格式化数值
    fmt_map = {
        "最新价": "{:.2f}",
        "涨跌幅": "{:.2f}%",
        "市盈率-动态": "{:.1f}",
        "市净率": "{:.2f}",
        "ROE": "{:.1f}%",
        "动量": "{:.1f}%",
        "价值得分": "{:.0f}",
        "质量得分": "{:.0f}",
        "动量得分": "{:.0f}",
        "估值得分": "{:.0f}",
        "综合得分": "{:.1f}",
    }

    for col, fmt in fmt_map.items():
        if col in display_df.columns:
            display_df[col] = display_df[col].apply(
                lambda x, f=fmt: f.format(x) if pd.notna(x) else "-"
            )

    st.dataframe(display_df.head(100), use_container_width=True, height=480)

    # 散点图
    section_title("因子分布图")

    chart_df = scored.head(200).copy()
    if "市盈率-动态" in chart_df.columns and "ROE" in chart_df.columns:
        # 市值转亿元用于气泡大小
        if "总市值" in chart_df.columns:
            chart_df["市值(亿)"] = pd.to_numeric(chart_df["总市值"], errors="coerce") / 1e8
        else:
            chart_df["市值(亿)"] = 100

        chart_df["PE"] = pd.to_numeric(chart_df["市盈率-动态"], errors="coerce")
        chart_df["ROE_val"] = pd.to_numeric(chart_df["ROE"], errors="coerce")
        chart_df["得分"] = pd.to_numeric(chart_df["综合得分"], errors="coerce")

        valid = chart_df.dropna(subset=["PE", "ROE_val", "得分"])
        valid = valid[(valid["PE"] > 0) & (valid["PE"] < 100)]

        if not valid.empty:
            fig = px.scatter(
                valid, x="PE", y="ROE_val",
                size="市值(亿)", color="得分",
                hover_data=["代码", "名称"],
                color_continuous_scale="RdYlGn",
                labels={"PE": "市盈率", "ROE_val": "ROE (%)", "市值(亿)": "市值(亿)"},
            )
            fig.update_layout(
                height=450,
                margin=dict(l=50, r=20, t=30, b=40),
                plot_bgcolor="#ffffff",
                paper_bgcolor="#ffffff",
                font=dict(color="#475569"),
                xaxis=dict(showgrid=True, gridcolor="rgba(0,0,0,0.06)"),
                yaxis=dict(showgrid=True, gridcolor="rgba(0,0,0,0.06)"),
            )
            st.plotly_chart(fig, use_container_width=True)

    # 导出 Excel
    section_title("导出")

    export_cols = ["代码", "名称", "最新价", "涨跌幅", "市盈率-动态", "市净率", "ROE", "动量",
                   "价值得分", "质量得分", "动量得分", "估值得分", "综合得分"]
    export_cols = [c for c in export_cols if c in scored.columns]
    export_df = scored[export_cols].copy()

    buf = BytesIO()
    export_df.to_excel(buf, index=False, sheet_name="选股结果")
    st.download_button(
        label="📥 下载 Excel",
        data=buf.getvalue(),
        file_name=f"选股结果_{datetime.now().strftime('%Y%m%d_%H%M')}.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
