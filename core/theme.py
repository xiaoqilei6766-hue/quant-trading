"""全局浅色主题 — 专业金融终端风格

所有页面统一引用: from core.theme import apply_theme, LIGHT_PLOTLY_LAYOUT, section_title
"""

import streamlit as st

# ── 全局 CSS ──

_GLOBAL_CSS = """
<style>
/* ── 全局字体 + 浅色背景 ── */
html, body, [class*="css"] {
    font-family: -apple-system, "PingFang SC", "Microsoft YaHei", "Helvetica Neue", sans-serif;
}
.stApp {
    background-color: #dce3ed;
    color: #1e293b;
}

/* ── Streamlit 基础元素 ── */
.stMarkdown p, .stMarkdown li, .stMarkdown span,
.stMarkdown h1, .stMarkdown h2, .stMarkdown h3, .stMarkdown h4,
label, .stCaption, [data-testid="stText"] {
    color: #1e293b;
}
[data-testid="stHorizontalBlock"] { color: #1e293b; }

/* ── st.caption ── */
[data-testid="stCaptionContainer"] { color: #64748b; }

/* ── st.Alert (info/warning/success/error) ── */
.stAlert {
    background-color: #ffffff;
    border: 1px solid rgba(0,0,0,0.08);
    border-radius: 8px;
}
.stAlert p, .stAlert span, .stAlert div { color: #334155; }

/* ── st.metric ── */
[data-testid="stMetric"] {
    background-color: #ffffff;
    border-radius: 8px;
    padding: 12px 14px;
    border: none;
    box-shadow: 0 1px 3px rgba(0,0,0,0.08);
}
[data-testid="stMetricLabel"] { color: #64748b; }
[data-testid="stMetricValue"] { color: #1e293b; }

/* ── st.tabs ── */
.stTabs [data-baseweb="tab-list"] { gap: 0; }
.stTabs [data-baseweb="tab"] {
    padding: 10px 20px;
    color: #475569;
    border-radius: 6px 6px 0 0;
}
.stTabs [aria-selected="true"] {
    background: #ffffff !important;
    color: #1e293b !important;
    border-bottom: 2px solid #8b1a1a;
}
.stTabs [data-baseweb="tab-highlight"] { background-color: #8b1a1a; }
.stTabs [data-baseweb="tab-panel"] { background-color: #dce3ed; }

/* ── st.expander ── */
.streamlit-expanderHeader { color: #1e293b; }
.streamlit-expanderContent { background-color: #dce3ed; }

/* ── 滚动条 ── */
::-webkit-scrollbar { width: 6px; height: 6px; }
::-webkit-scrollbar-track { background: #dce3ed; }
::-webkit-scrollbar-thumb { background: #94a3b8; border-radius: 3px; }

/* ── 页面标题栏（暗红渐变） ── */
.trading-header {
    background: linear-gradient(135deg, #fecaca 0%, #fca5a5 50%, #f87171 100%);
    padding: 18px 24px;
    border-radius: 8px;
    margin-bottom: 16px;
    display: flex;
    align-items: center;
    justify-content: space-between;
}
.trading-header h1 { color: #7f1d1d; font-size: 22px; font-weight: 600; margin: 0; }
.trading-header .badge {
    background: #22c55e; color: #fff;
    padding: 4px 14px; border-radius: 20px; font-size: 12px; font-weight: 500;
}
.trading-header .badge-blue {
    background: #3b82f6; color: #fff;
    padding: 4px 14px; border-radius: 20px; font-size: 12px; font-weight: 500;
}

/* ── 区块标题（暗红左边框） ── */
.section-title {
    font-size: 15px; font-weight: 600; color: #8b1a1a;
    padding: 10px 0 8px 12px;
    border-left: 3px solid #8b1a1a;
    margin: 24px 0 12px 0;
}

/* ── KPI 卡片 ── */
.kpi-row { display: grid; gap: 12px; margin-bottom: 20px; }
.kpi-row.cols-3 { grid-template-columns: repeat(3, 1fr); }
.kpi-row.cols-4 { grid-template-columns: repeat(4, 1fr); }
.kpi-row.cols-5 { grid-template-columns: repeat(5, 1fr); }
.kpi-card {
    background: #ffffff;
    border: none;
    border-radius: 8px; padding: 16px 18px;
    position: relative; overflow: hidden;
    box-shadow: 0 1px 3px rgba(0,0,0,0.08);
}
.kpi-card::before {
    content: ""; position: absolute; top: 0; left: 0; right: 0;
    height: 2px; background: #8b1a1a;
}
.kpi-card.card-up::before { background: #c62828; }
.kpi-card.card-down::before { background: #16a34a; }
.kpi-label { font-size: 12px; color: #64748b; letter-spacing: 0.5px; margin-bottom: 6px; }
.kpi-value {
    font-size: 22px; font-weight: 700; color: #1e293b;
    font-variant-numeric: tabular-nums; line-height: 1.2;
}
.kpi-delta { font-size: 13px; font-weight: 500; margin-top: 4px; font-variant-numeric: tabular-nums; }
.delta-up { color: #c62828; }
.delta-down { color: #16a34a; }
.delta-flat { color: #64748b; }

/* ── 专业数据表格 ── */
.pro-table {
    width: 100%; border-collapse: collapse;
    font-size: 13px; font-variant-numeric: tabular-nums;
    border: 1px solid rgba(0,0,0,0.08);
    border-radius: 8px; overflow: hidden;
    background: #ffffff;
}
.pro-table thead th {
    background: #e8ecf2; color: #475569;
    padding: 10px 14px; text-align: right;
    font-weight: 500; font-size: 12px; letter-spacing: 0.3px;
    border-bottom: 1px solid rgba(0,0,0,0.08); white-space: nowrap;
}
.pro-table thead th:nth-child(1),
.pro-table thead th:nth-child(2) { text-align: left; }
.pro-table tbody td {
    padding: 10px 14px; text-align: right; color: #1e293b;
    border-bottom: 1px solid rgba(0,0,0,0.05);
}
.pro-table tbody td:nth-child(1),
.pro-table tbody td:nth-child(2) { text-align: left; }
.pro-table tbody tr:nth-child(even) { background: rgba(0,0,0,0.02); }
.pro-table tbody tr:hover { background: rgba(139,26,26,0.06); }

/* ── 涨跌颜色（浅色背景上用深色字体） ── */
.t-up { color: #c62828 !important; }
.t-down { color: #16a34a !important; }
.t-code { font-family: "SF Mono", "Menlo", "Consolas", monospace; font-size: 12px; color: #475569; }

/* ── 标签 badges ── */
.badge-ok { background: rgba(198,40,40,0.1); color: #c62828; padding: 2px 10px; border-radius: 4px; font-size: 12px; font-weight: 500; }
.badge-fail { background: rgba(22,163,74,0.1); color: #16a34a; padding: 2px 10px; border-radius: 4px; font-size: 12px; font-weight: 500; }
.badge-reject { background: rgba(217,119,6,0.1); color: #b45309; padding: 2px 10px; border-radius: 4px; font-size: 12px; font-weight: 500; }
.badge-buy { background: rgba(198,40,40,0.08); color: #c62828; padding: 2px 8px; border-radius: 3px; font-size: 11px; }
.badge-sell { background: rgba(22,163,74,0.08); color: #16a34a; padding: 2px 8px; border-radius: 3px; font-size: 11px; }

/* ── 空状态 ── */
.empty-state {
    text-align: center; padding: 40px 20px; color: #64748b; font-size: 14px;
    border: 1px dashed rgba(0,0,0,0.12); border-radius: 8px;
    background: rgba(255,255,255,0.6);
}

/* ── 统计卡片行 ── */
.stat-row { display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; margin-top: 14px; }
.stat-item {
    background: #ffffff; border: none;
    border-radius: 6px; padding: 12px 14px; text-align: center;
    box-shadow: 0 1px 3px rgba(0,0,0,0.08);
}
.stat-label { font-size: 11px; color: #64748b; margin-bottom: 4px; }
.stat-value { font-size: 16px; font-weight: 600; color: #1e293b; font-variant-numeric: tabular-nums; }

/* ── Sidebar（暗红色调，深色背景 + 浅色字） ── */
section[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #1a0808 0%, #111827 100%);
}
section[data-testid="stSidebar"] .stMarkdown p,
section[data-testid="stSidebar"] .stMarkdown li,
section[data-testid="stSidebar"] label,
section[data-testid="stSidebar"] span { color: #f0c0c0; }
section[data-testid="stSidebar"] h1,
section[data-testid="stSidebar"] h2,
section[data-testid="stSidebar"] h3 { color: #ef4444; }
section[data-testid="stSidebar"] hr { border-color: rgba(255,255,255,0.12); }
section[data-testid="stSidebar"] .stButton button {
    background-color: #8b1a1a;
    color: #fff;
    border: none;
}
section[data-testid="stSidebar"] .stButton button:hover {
    background-color: #a01e1e;
    color: #fff;
}
section[data-testid="stSidebar"] .stSelectbox label,
section[data-testid="stSidebar"] .stNumberInput label,
section[data-testid="stSidebar"] .stSlider label,
section[data-testid="stSidebar"] .stTextInput label { color: #fca5a5; }
</style>
"""

# ── Plotly 浅色主题默认布局 ──

LIGHT_PLOTLY_LAYOUT = dict(
    plot_bgcolor="#ffffff",
    paper_bgcolor="#ffffff",
    font=dict(color="#475569", family="-apple-system, PingFang SC, sans-serif", size=12),
    xaxis=dict(
        showgrid=True, gridcolor="rgba(0,0,0,0.06)",
        zeroline=False, showline=False,
    ),
    yaxis=dict(
        showgrid=True, gridcolor="rgba(0,0,0,0.06)",
        zeroline=False, showline=False,
    ),
    legend=dict(font=dict(color="#475569", size=12)),
    margin=dict(l=50, r=20, t=30, b=30),
    hovermode="x unified",
)

# 向后兼容
DARK_PLOTLY_LAYOUT = LIGHT_PLOTLY_LAYOUT


# ── 工具函数 ──

def apply_theme():
    """在页面顶部注入全局主题 CSS（每个页面调用一次）"""
    st.markdown(_GLOBAL_CSS, unsafe_allow_html=True)


def section_title(text: str):
    """渲染区块标题（暗红左边框风格）"""
    st.markdown(f'<div class="section-title">{text}</div>', unsafe_allow_html=True)


def page_header(title: str, badge: str = "运行中", badge_color: str = "badge"):
    """渲染页面顶部标题栏"""
    st.markdown(f"""
<div class="trading-header">
    <h1>{title}</h1>
    <span class="{badge_color}">● {badge}</span>
</div>
""", unsafe_allow_html=True)


def kpi_cards(items: list[dict]):
    """渲染 KPI 卡片行

    items: [{"label": "总资产", "value": "100,000", "delta": "+5.2%", "direction": "up"}]
    direction: "up" | "down" | "flat" | None
    """
    cols = len(items)
    html = f'<div class="kpi-row cols-{cols}">'
    for item in items:
        card_cls = ""
        d = item.get("direction")
        if d == "up":
            card_cls = "card-up"
        elif d == "down":
            card_cls = "card-down"

        delta_html = ""
        if "delta" in item:
            delta_cls = f"delta-{d or 'flat'}"
            delta_html = f'<div class="kpi-delta {delta_cls}">{item["delta"]}</div>'

        html += f"""
<div class="kpi-card {card_cls}">
    <div class="kpi-label">{item['label']}</div>
    <div class="kpi-value">{item['value']}</div>
    {delta_html}
</div>"""
    html += "</div>"
    st.markdown(html, unsafe_allow_html=True)


def pnl_class(val) -> str:
    """返回盈亏 CSS class"""
    if val > 0:
        return "t-up"
    elif val < 0:
        return "t-down"
    return ""
