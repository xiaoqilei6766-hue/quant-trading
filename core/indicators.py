"""技术指标计算模块

基于 ta 库封装，提供统一的 A 股技术指标接口。
所有函数接收 DataFrame，原地添加指标列后返回。
"""


def add_ma(df, periods=(5, 10, 20, 60)):
    """添加简单移动平均线 MA"""
    for p in periods:
        df[f"MA_{p}"] = df["收盘"].rolling(window=p, min_periods=1).mean()
    return df


def add_ema(df, periods=(12, 26)):
    """添加指数移动平均线 EMA"""
    for p in periods:
        df[f"EMA_{p}"] = df["收盘"].ewm(span=p, adjust=False).mean()
    return df


def add_macd(df, fast=12, slow=26, signal=9):
    """添加 MACD 指标（DIF / DEA / MACD柱）"""
    import ta

    macd = ta.trend.MACD(
        close=df["收盘"], window_slow=slow, window_fast=fast, window_sign=signal
    )
    df["MACD_DIF"] = macd.macd()
    df["MACD_DEA"] = macd.macd_signal()
    df["MACD"] = macd.macd_diff() * 2  # A 股习惯乘 2
    return df


def add_rsi(df, period=14):
    """添加 RSI 指标（0-100）"""
    import ta

    df[f"RSI_{period}"] = ta.momentum.RSIIndicator(
        close=df["收盘"], window=period
    ).rsi()
    return df


def add_bollinger(df, period=20, std_dev=2):
    """添加布林带（上轨 / 中轨 / 下轨）"""
    import ta

    bb = ta.volatility.BollingerBands(
        close=df["收盘"], window=period, window_dev=std_dev
    )
    df["BOLL_HIGH"] = bb.bollinger_hband()
    df["BOLL_MID"] = bb.bollinger_mavg()
    df["BOLL_LOW"] = bb.bollinger_lband()
    return df


def add_kdj(df, period=9, k_period=3, d_period=3):
    """添加 KDJ 指标"""
    import ta

    stoch = ta.momentum.StochasticOscillator(
        high=df["最高"],
        low=df["最低"],
        close=df["收盘"],
        window=period,
        smooth_window=k_period,
    )
    df["KDJ_K"] = stoch.stoch()
    df["KDJ_D"] = stoch.stoch_signal()
    df["KDJ_J"] = 3 * df["KDJ_K"] - 2 * df["KDJ_D"]
    return df


def add_atr(df, period=14):
    """添加 ATR（真实波幅均值）"""
    high_low = df["最高"] - df["最低"]
    high_close = (df["最高"] - df["收盘"].shift(1)).abs()
    low_close = (df["最低"] - df["收盘"].shift(1)).abs()
    tr = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)
    df[f"ATR_{period}"] = tr.rolling(window=period, min_periods=1).mean()
    return df


# ── 需要的 import 放在函数内部以避免顶层依赖 ──
import pandas as pd  # noqa: E402
