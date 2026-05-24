"""多因子选股模型

基于基本面因子（PE、PB、ROE、动量）的百分位排名打分系统。
ROE 通过杜邦恒等式简化：ROE ≈ PB / PE。
"""

import pandas as pd


def compute_roe(stock_df):
    """从 PE、PB 估算 ROE（ROE ≈ PB / PE）"""
    df = stock_df.copy()
    pe = pd.to_numeric(df.get("市盈率-动态", pd.Series(dtype=float)), errors="coerce")
    pb = pd.to_numeric(df.get("市净率", pd.Series(dtype=float)), errors="coerce")
    df["ROE"] = pb / pe * 100  # 百分比
    return df


def compute_momentum(daily_df):
    """计算动量（最近 20 日涨跌幅）"""
    if daily_df.empty or len(daily_df) < 5:
        return None
    closes = daily_df["收盘"].values
    if len(closes) >= 20:
        return (closes[-1] - closes[-20]) / closes[-20] * 100
    return (closes[-1] - closes[0]) / closes[0] * 100


def compute_factor_scores(stock_df, weights=None):
    """
    多因子打分

    参数:
        stock_df: 含 市盈率-动态、市净率、ROE、动量 列的 DataFrame
        weights: dict，各因子权重，默认等权

    返回:
        原 DataFrame 新增列: 价值得分、质量得分、动量得分、估值得分、综合得分
    """
    if weights is None:
        weights = {"价值": 0.25, "质量": 0.25, "动量": 0.25, "估值": 0.25}

    df = stock_df.copy()

    pe = pd.to_numeric(df.get("市盈率-动态", pd.Series(dtype=float)), errors="coerce")
    pb = pd.to_numeric(df.get("市净率", pd.Series(dtype=float)), errors="coerce")
    roe = pd.to_numeric(df.get("ROE", pd.Series(dtype=float)), errors="coerce")
    momentum = pd.to_numeric(df.get("动量", pd.Series(dtype=float)), errors="coerce")

    # 价值因子：PE 越低得分越高（取倒数排名，排除负值）
    valid_pe = pe[pe > 0]
    pe_inv = 1.0 / valid_pe
    df["价值得分"] = pe_inv.rank(pct=True) * 100
    df.loc[pe <= 0, "价值得分"] = 0

    # 质量因子：ROE 越高得分越高
    df["质量得分"] = roe.rank(pct=True) * 100
    df.loc[roe.isna(), "质量得分"] = 0

    # 动量因子：适度正动量得分高（排名百分位）
    df["动量得分"] = momentum.rank(pct=True) * 100
    df.loc[momentum.isna(), "动量得分"] = 0

    # 估值因子：PB 越低得分越高（取倒数排名，排除负值）
    valid_pb = pb[pb > 0]
    pb_inv = 1.0 / valid_pb
    df["估值得分"] = pb_inv.rank(pct=True) * 100
    df.loc[pb <= 0, "估值得分"] = 0

    # 综合得分
    df["综合得分"] = (
        df["价值得分"] * weights.get("价值", 0.25)
        + df["质量得分"] * weights.get("质量", 0.25)
        + df["动量得分"] * weights.get("动量", 0.25)
        + df["估值得分"] * weights.get("估值", 0.25)
    )

    return df
