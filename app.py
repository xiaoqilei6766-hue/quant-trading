"""A 股量化交易平台 - Streamlit 主入口"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import streamlit as st
from core.theme import apply_theme, page_header

st.set_page_config(
    page_title="A 股量化交易平台",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded",
)

apply_theme()

page_header("A 股量化交易平台", "6 大模块就绪", "badge-blue")

# ── 功能模块卡片 ──

st.markdown("""
<div style="display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin-bottom:24px">

<div style="background:#fff;border-radius:8px;padding:18px 20px;box-shadow:0 1px 3px rgba(0,0,0,0.08)">
    <div style="font-size:13px;color:#8b1a1a;margin-bottom:6px;font-weight:600">市场总览</div>
    <div style="font-size:15px;color:#1e293b;font-weight:600">大盘指数 · 行业板块</div>
    <div style="font-size:12px;color:#64748b;margin-top:6px">指数走势、板块热力图、涨跌排行</div>
</div>

<div style="background:#fff;border-radius:8px;padding:18px 20px;box-shadow:0 1px 3px rgba(0,0,0,0.08)">
    <div style="font-size:13px;color:#8b1a1a;margin-bottom:6px;font-weight:600">回测系统</div>
    <div style="font-size:15px;color:#1e293b;font-weight:600">策略回测 · 绩效评估</div>
    <div style="font-size:12px;color:#64748b;margin-top:6px">5 大策略、K 线 + 买卖点、夏普 / 回撤</div>
</div>

<div style="background:#fff;border-radius:8px;padding:18px 20px;box-shadow:0 1px 3px rgba(0,0,0,0.08)">
    <div style="font-size:13px;color:#8b1a1a;margin-bottom:6px;font-weight:600">个股分析</div>
    <div style="font-size:15px;color:#1e293b;font-weight:600">K 线 · 技术指标</div>
    <div style="font-size:12px;color:#64748b;margin-top:6px">MA / MACD / RSI / KDJ / BOLL 叠加分析</div>
</div>

<div style="background:#fff;border-radius:8px;padding:18px 20px;box-shadow:0 1px 3px rgba(0,0,0,0.08)">
    <div style="font-size:13px;color:#8b1a1a;margin-bottom:6px;font-weight:600">选股器</div>
    <div style="font-size:15px;color:#1e293b;font-weight:600">多因子筛选 · 打分排序</div>
    <div style="font-size:12px;color:#64748b;margin-top:6px">PE / PB / ROE / 动量四维打分、Excel 导出</div>
</div>

<div style="background:#fff;border-radius:8px;padding:18px 20px;box-shadow:0 1px 3px rgba(0,0,0,0.08)">
    <div style="font-size:13px;color:#8b1a1a;margin-bottom:6px;font-weight:600">信号扫描</div>
    <div style="font-size:15px;color:#1e293b;font-weight:600">全市场扫描 · 信号检测</div>
    <div style="font-size:12px;color:#64748b;margin-top:6px">5 策略实时扫描、买卖信号、Excel 导出</div>
</div>

<div style="background:#fff;border-radius:8px;padding:18px 20px;box-shadow:0 1px 3px rgba(0,0,0,0.08)">
    <div style="font-size:13px;color:#8b1a1a;margin-bottom:6px;font-weight:600">模拟交易</div>
    <div style="font-size:15px;color:#1e293b;font-weight:600">模拟盘 · 风控 · 自动交易</div>
    <div style="font-size:12px;color:#64748b;margin-top:6px">持仓管理、信号自动执行、权益曲线</div>
</div>

</div>
""", unsafe_allow_html=True)

# ── 快速开始 ──

st.markdown("""
<div style="background:#fff;border-radius:8px;padding:20px 24px;margin-bottom:20px;box-shadow:0 1px 3px rgba(0,0,0,0.08)">
<div style="font-size:15px;font-weight:600;color:#1e293b;margin-bottom:12px;border-left:3px solid #8b1a1a;padding-left:12px">快速开始</div>
<div style="color:#475569;font-size:14px;line-height:2">
1. 点击左侧 <span style="color:#1e293b;font-weight:500">「市场总览」</span> 查看大盘行情<br>
2. 点击 <span style="color:#1e293b;font-weight:500">「回测系统」</span> 测试交易策略<br>
3. 点击 <span style="color:#1e293b;font-weight:500">「个股分析」</span> 查看 K 线和技术指标<br>
4. 点击 <span style="color:#1e293b;font-weight:500">「选股器」</span> 按 PE/PB/ROE/动量筛选<br>
5. 点击 <span style="color:#1e293b;font-weight:500">「信号扫描」</span> 全市场扫描买卖信号<br>
6. 点击 <span style="color:#1e293b;font-weight:500">「模拟交易」</span> 管理模拟盘
</div>
</div>
""", unsafe_allow_html=True)

# ── 策略 + 技术栈 ──

col_left, col_right = st.columns(2)

with col_left:
    st.markdown("""
<div style="background:#fff;border-radius:8px;padding:18px 20px;box-shadow:0 1px 3px rgba(0,0,0,0.08)">
<div style="font-size:15px;font-weight:600;color:#1e293b;margin-bottom:12px;border-left:3px solid #8b1a1a;padding-left:12px">可用策略（5 个）</div>
<div style="color:#475569;font-size:13px;line-height:2.2">
<span style="color:#c62828">●</span> <b style="color:#1e293b">均线交叉</b> — 短期均线上穿长期买入，下穿卖出<br>
<span style="color:#3b82f6">●</span> <b style="color:#1e293b">MACD</b> — DIF 上穿 DEA 金叉买入，死叉卖出<br>
<span style="color:#7c3aed">●</span> <b style="color:#1e293b">RSI</b> — 超卖区拐头买入，超买区卖出<br>
<span style="color:#d97706">●</span> <b style="color:#1e293b">布林带</b> — 价格触及下轨买入，上轨卖出<br>
<span style="color:#059669">●</span> <b style="color:#1e293b">多因子</b> — MA + MACD + RSI 综合打分交易
</div>
</div>
""", unsafe_allow_html=True)

with col_right:
    st.markdown("""
<div style="background:#fff;border-radius:8px;padding:18px 20px;box-shadow:0 1px 3px rgba(0,0,0,0.08)">
<div style="font-size:15px;font-weight:600;color:#1e293b;margin-bottom:12px;border-left:3px solid #8b1a1a;padding-left:12px">技术栈</div>
<div style="color:#475569;font-size:13px;line-height:2.2">
<span style="color:#64748b">数据源</span> <span style="color:#1e293b">AkShare（免费 A 股数据）</span><br>
<span style="color:#64748b">前端</span> <span style="color:#1e293b">Streamlit（多页面应用）</span><br>
<span style="color:#64748b">图表</span> <span style="color:#1e293b">Plotly（交互式 K 线 / 净值曲线）</span><br>
<span style="color:#64748b">指标</span> <span style="color:#1e293b">ta 库（MA / MACD / RSI / BOLL / KDJ / ATR）</span><br>
<span style="color:#64748b">模型</span> <span style="color:#1e293b">PE + PB + ROE + 动量多因子打分</span>
</div>
</div>
""", unsafe_allow_html=True)

# ── Footer ──
st.markdown("<br>", unsafe_allow_html=True)
st.caption("A 股量化交易平台 v0.4 | 数据仅供参考，不构成投资建议")
