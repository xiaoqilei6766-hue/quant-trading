"""技术指标模块测试"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

import pandas as pd
import numpy as np
import pytest

from core.indicators import add_ma, add_ema, add_macd, add_rsi, add_bollinger, add_kdj, add_atr


@pytest.fixture
def sample_data():
    """生成模拟行情数据"""
    np.random.seed(42)
    n = 100
    dates = pd.date_range("2024-01-01", periods=n, freq="B")
    close = 10 + np.cumsum(np.random.randn(n) * 0.3)
    return pd.DataFrame({
        "日期": dates,
        "开盘": close + np.random.randn(n) * 0.1,
        "收盘": close,
        "最高": close + abs(np.random.randn(n) * 0.2),
        "最低": close - abs(np.random.randn(n) * 0.2),
        "成交量": np.random.randint(10000, 100000, n),
    })


def test_add_ma(sample_data):
    df = add_ma(sample_data, (5, 20))
    assert "MA_5" in df.columns
    assert "MA_20" in df.columns
    assert len(df["MA_5"]) == len(df)
    # MA_5 第一个值应等于第一个收盘价（min_periods=1）
    assert df["MA_5"].iloc[0] == df["收盘"].iloc[0]


def test_add_ema(sample_data):
    df = add_ema(sample_data, (12,))
    assert "EMA_12" in df.columns
    assert len(df["EMA_12"]) == len(df)


def test_add_macd(sample_data):
    df = add_macd(sample_data)
    assert "MACD_DIF" in df.columns
    assert "MACD_DEA" in df.columns
    assert "MACD" in df.columns


def test_add_rsi(sample_data):
    df = add_rsi(sample_data, 14)
    assert "RSI_14" in df.columns
    # RSI 值应在 0-100 之间（忽略 NaN）
    rsi = df["RSI_14"].dropna()
    assert rsi.min() >= 0
    assert rsi.max() <= 100


def test_add_bollinger(sample_data):
    df = add_bollinger(sample_data)
    assert "BOLL_HIGH" in df.columns
    assert "BOLL_MID" in df.columns
    assert "BOLL_LOW" in df.columns
    # 上轨 > 中轨 > 下轨
    valid = df.dropna(subset=["BOLL_HIGH", "BOLL_LOW"])
    assert (valid["BOLL_HIGH"] >= valid["BOLL_MID"]).all()
    assert (valid["BOLL_MID"] >= valid["BOLL_LOW"]).all()


def test_add_kdj(sample_data):
    df = add_kdj(sample_data)
    assert "KDJ_K" in df.columns
    assert "KDJ_D" in df.columns
    assert "KDJ_J" in df.columns


def test_add_atr(sample_data):
    df = add_atr(sample_data)
    assert "ATR_14" in df.columns
    # ATR 应为正值
    assert (df["ATR_14"] >= 0).all()
