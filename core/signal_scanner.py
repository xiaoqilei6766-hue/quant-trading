"""信号扫描模块

独立的信号检测逻辑，用于全市场扫描。
不复用 on_bar，而是直接检查最新 bar 是否满足买卖条件。
"""

from core import indicators


def _safe_val(series, idx):
    """安全取值，越界返回 None"""
    if idx < 0 or idx >= len(series):
        return None
    val = series.iloc[idx]
    if val != val:  # NaN check
        return None
    return val


def detect_ma_cross(df, short_period=5, long_period=20):
    """均线交叉信号"""
    if len(df) < long_period + 1:
        return None

    df = indicators.add_ma(df.copy(), (short_period, long_period))
    short_col = f"MA_{short_period}"
    long_col = f"MA_{long_period}"

    i = len(df) - 1
    short_now = _safe_val(df[short_col], i)
    long_now = _safe_val(df[long_col], i)
    short_prev = _safe_val(df[short_col], i - 1)
    long_prev = _safe_val(df[long_col], i - 1)

    if None in (short_now, long_now, short_prev, long_prev):
        return None

    if short_prev <= long_prev and short_now > long_now:
        return {"type": "买入", "reason": f"MA{short_period}/{long_period} 金叉", "strength": "中"}
    if short_prev >= long_prev and short_now < long_now:
        return {"type": "卖出", "reason": f"MA{short_period}/{long_period} 死叉", "strength": "中"}
    return None


def detect_macd(df, fast=12, slow=26, signal=9):
    """MACD 信号"""
    if len(df) < slow + signal:
        return None

    df = indicators.add_macd(df.copy(), fast, slow, signal)
    i = len(df) - 1

    dif = _safe_val(df["MACD_DIF"], i)
    dea = _safe_val(df["MACD_DEA"], i)
    prev_dif = _safe_val(df["MACD_DIF"], i - 1)
    prev_dea = _safe_val(df["MACD_DEA"], i - 1)

    if None in (dif, dea, prev_dif, prev_dea):
        return None

    if prev_dif <= prev_dea and dif > dea:
        return {"type": "买入", "reason": "MACD 金叉", "strength": "强" if dif < 0 else "中"}
    if prev_dif >= prev_dea and dif < dea:
        return {"type": "卖出", "reason": "MACD 死叉", "strength": "强" if dif > 0 else "中"}
    return None


def detect_rsi(df, period=14, oversold=30, overbought=70):
    """RSI 信号"""
    if len(df) < period + 3:
        return None

    df = indicators.add_rsi(df.copy(), period)
    col = f"RSI_{period}"
    i = len(df) - 1

    rsi = _safe_val(df[col], i)
    prev_rsi = _safe_val(df[col], i - 1)
    prev2_rsi = _safe_val(df[col], i - 2)

    if None in (rsi, prev_rsi, prev2_rsi):
        return None

    turning_up = prev_rsi < prev2_rsi and rsi > prev_rsi
    turning_down = prev_rsi > prev2_rsi and rsi < prev_rsi

    if rsi < oversold and turning_up:
        return {"type": "买入", "reason": f"RSI 超卖反弹({rsi:.0f})", "strength": "强"}
    if rsi > overbought:
        return {"type": "卖出", "reason": f"RSI 超买({rsi:.0f})", "strength": "强"}
    if turning_down and rsi > 50:
        return {"type": "卖出", "reason": f"RSI 拐头向下({rsi:.0f})", "strength": "中"}
    return None


def detect_bollinger(df, period=20, std_dev=2):
    """布林带信号"""
    if len(df) < period + 2:
        return None

    df = indicators.add_bollinger(df.copy(), period, std_dev)
    i = len(df) - 1

    close = _safe_val(df["收盘"], i)
    prev_close = _safe_val(df["收盘"], i - 1)
    upper = _safe_val(df["BOLL_HIGH"], i)
    lower = _safe_val(df["BOLL_LOW"], i)
    prev_lower = _safe_val(df["BOLL_LOW"], i - 1)
    prev_upper = _safe_val(df["BOLL_HIGH"], i - 1)

    if None in (close, prev_close, upper, lower, prev_lower, prev_upper):
        return None

    if prev_close <= prev_lower and close > lower:
        return {"type": "买入", "reason": "布林带触下轨反弹", "strength": "强"}
    if close >= upper:
        return {"type": "卖出", "reason": "布林带触上轨", "strength": "中"}
    return None


def detect_multi_factor(df, ma_period=20, rsi_period=14, buy_threshold=2, sell_threshold=0):
    """多因子信号"""
    if len(df) < max(ma_period, rsi_period) + 5:
        return None

    df = indicators.add_ma(df.copy(), (ma_period,))
    df = indicators.add_macd(df)
    df = indicators.add_rsi(df, rsi_period)

    i = len(df) - 1
    close = _safe_val(df["收盘"], i)
    ma_val = _safe_val(df[f"MA_{ma_period}"], i)
    dif = _safe_val(df["MACD_DIF"], i)
    dea = _safe_val(df["MACD_DEA"], i)
    rsi = _safe_val(df[f"RSI_{rsi_period}"], i)

    if None in (close, ma_val, dif, dea, rsi):
        return None

    score = 0
    reasons = []

    if close > ma_val:
        score += 1
        reasons.append("价格>MA")
    else:
        score -= 1
        reasons.append("价格<MA")

    if dif > dea:
        score += 1
        reasons.append("MACD多头")
    else:
        score -= 1
        reasons.append("MACD空头")

    if rsi < 40:
        score += 1
        reasons.append(f"RSI超卖({rsi:.0f})")
    elif rsi > 60:
        score -= 1
        reasons.append(f"RSI超买({rsi:.0f})")

    reason_str = " | ".join(reasons)

    if score >= buy_threshold:
        return {"type": "买入", "reason": f"多因子(得分{score}) {reason_str}", "strength": "强" if score >= 3 else "中"}
    if score <= sell_threshold:
        return {"type": "卖出", "reason": f"多因子(得分{score}) {reason_str}", "strength": "中"}
    return None


# 策略名 → 检测函数的映射
DETECTORS = {
    "均线交叉": detect_ma_cross,
    "MACD": detect_macd,
    "RSI": detect_rsi,
    "布林带": detect_bollinger,
    "多因子": detect_multi_factor,
}


def scan_stock(daily_df, strategy_name):
    """扫描单只股票的最新信号"""
    detector = DETECTORS.get(strategy_name)
    if detector is None or daily_df is None or daily_df.empty:
        return None
    return detector(daily_df)
