"""AkShare 数据获取 + SQLite 本地缓存"""

import json
import sqlite3
import time
from datetime import datetime
from pathlib import Path

import pandas as pd

from config import DB_PATH, CACHE_TTL


def _df_to_json(df):
    """DataFrame 转可序列化的 dict"""
    df = df.copy()
    for col in df.columns:
        if pd.api.types.is_datetime64_any_dtype(df[col]):
            df[col] = df[col].astype(str)
    return df.to_dict(orient="records")


def _json_to_df(records, date_col="日期"):
    """JSON records 转 DataFrame"""
    df = pd.DataFrame(records)
    if date_col and date_col in df.columns:
        df[date_col] = pd.to_datetime(df[date_col])
    return df


class DataFetcher:
    """A 股数据获取器，内置 SQLite 缓存"""

    def __init__(self):
        self.db_path = str(DB_PATH)
        self._init_db()

    def _init_db(self):
        conn = sqlite3.connect(self.db_path)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS cache (
                key TEXT PRIMARY KEY,
                data TEXT,
                updated_at REAL
            )
        """)
        conn.commit()
        conn.close()

    def _get_cache(self, key):
        conn = sqlite3.connect(self.db_path)
        row = conn.execute(
            "SELECT data, updated_at FROM cache WHERE key = ?", (key,)
        ).fetchone()
        conn.close()
        if row and time.time() - row[1] < CACHE_TTL:
            return _json_to_df(json.loads(row[0]))
        return None

    def _set_cache(self, key, df):
        conn = sqlite3.connect(self.db_path)
        conn.execute(
            "INSERT OR REPLACE INTO cache (key, data, updated_at) VALUES (?, ?, ?)",
            (key, json.dumps(_df_to_json(df)), time.time()),
        )
        conn.commit()
        conn.close()

    # ── 公开接口 ──────────────────────────────────────────

    @staticmethod
    def _code_to_sina_symbol(code: str) -> str:
        """将 6 位代码转为新浪格式（sz000001 / sh600519）"""
        if code.startswith(("sh", "sz")):
            return code
        if code.startswith(("6", "9")):
            return f"sh{code}"
        return f"sz{code}"

    def fetch_stock_daily(self, code, start_date, end_date, adjust="qfq"):
        """
        获取个股日线数据（前复权）

        优先使用新浪数据源（更稳定），返回统一中文列名。

        参数:
            code: 股票代码，如 "000001"
            start_date: 起始日期 "YYYYMMDD"
            end_date: 结束日期 "YYYYMMDD"
            adjust: 复权类型 "qfq"(前复权) / "hfq"(后复权) / ""(不复权)

        返回:
            DataFrame，列: 日期, 开盘, 收盘, 最高, 最低, 成交量, 成交额
        """
        import akshare as ak

        cache_key = f"daily:{code}:{start_date}:{end_date}:{adjust}"
        cached = self._get_cache(cache_key)
        if cached is not None:
            return cached

        symbol = self._code_to_sina_symbol(code)
        adj = adjust if adjust else ""

        try:
            df = ak.stock_zh_a_daily(
                symbol=symbol,
                start_date=start_date,
                end_date=end_date,
                adjust=adj,
            )
        except Exception:
            # 新浪失败时回退东方财富
            try:
                df = ak.stock_zh_a_hist(
                    symbol=code,
                    period="daily",
                    start_date=start_date,
                    end_date=end_date,
                    adjust=adjust,
                )
                if df is not None and not df.empty:
                    df["日期"] = pd.to_datetime(df["日期"])
                    self._set_cache(cache_key, df)
                    return df
            except Exception:
                pass
            raise RuntimeError(f"获取 {code} 日线数据失败（新浪和东方财富均不可用）")

        if df is None or df.empty:
            return pd.DataFrame()

        # 统一列名为中文
        rename_map = {
            "date": "日期", "open": "开盘", "high": "最高",
            "low": "最低", "close": "收盘", "volume": "成交量",
            "amount": "成交额",
        }
        df = df.rename(columns=rename_map)
        df["日期"] = pd.to_datetime(df["日期"])
        df = df.reset_index(drop=True)

        self._set_cache(cache_key, df)
        return df

    def fetch_stock_list(self):
        """
        获取 A 股全量股票列表（含实时行情）

        返回:
            DataFrame，含 代码、名称、最新价、涨跌幅、成交量、市盈率、市净率 等
        """
        import akshare as ak

        cache_key = "stock_list:all"
        cached = self._get_cache(cache_key)
        if cached is not None:
            return cached

        try:
            df = ak.stock_zh_a_spot_em()
        except Exception as e:
            raise RuntimeError(f"获取股票列表失败: {e}")

        self._set_cache(cache_key, df)
        return df

    def fetch_index_daily(self, code, start_date, end_date):
        """
        获取指数日线数据（腾讯数据源）

        参数:
            code: 指数代码，带前缀如 "sh000300" 或 "sz399001"
            start_date: 起始日期 "YYYYMMDD"
            end_date: 结束日期 "YYYYMMDD"
        """
        import akshare as ak

        cache_key = f"index:{code}:{start_date}:{end_date}"
        cached = self._get_cache(cache_key)
        if cached is not None:
            return cached

        try:
            df = ak.stock_zh_index_daily_tx(symbol=code, start_date=start_date, end_date=end_date)
        except Exception as e:
            raise RuntimeError(f"获取指数 {code} 数据失败: {e}")

        if df is None or df.empty:
            return pd.DataFrame()

        # 统一列名
        rename_map = {"date": "日期", "open": "开盘", "close": "收盘",
                       "high": "最高", "low": "最低", "amount": "成交量"}
        df = df.rename(columns=rename_map)

        if "日期" in df.columns:
            df["日期"] = pd.to_datetime(df["日期"])

        self._set_cache(cache_key, df)
        return df

    def fetch_index_spot(self):
        """
        获取沪深重要指数实时行情（新浪数据源）

        返回:
            DataFrame，含 代码、名称、最新价、涨跌幅 等
            代码带 sh/sz 前缀，如 sh000001
        """
        import akshare as ak

        cache_key = "index_spot:沪深重要指数"
        cached = self._get_cache(cache_key)
        if cached is not None:
            return cached

        try:
            df = ak.stock_zh_index_spot_sina()
        except Exception as e:
            raise RuntimeError(f"获取指数实时行情失败: {e}")

        self._set_cache(cache_key, df)
        return df

    def fetch_industry_board(self):
        """
        获取行业板块列表（同花顺数据源）

        返回:
            DataFrame，含 板块、涨跌幅、总成交额、上涨家数、下跌家数 等
        """
        import akshare as ak

        cache_key = "industry_board:all"
        cached = self._get_cache(cache_key)
        if cached is not None:
            return cached

        try:
            df = ak.stock_board_industry_summary_ths()
        except Exception as e:
            raise RuntimeError(f"获取行业板块数据失败: {e}")

        self._set_cache(cache_key, df)
        return df

    def fetch_stock_daily_batch(self, codes, start_date, end_date, progress_callback=None):
        """
        批量获取多只股票日线数据

        参数:
            codes: 股票代码列表
            start_date / end_date: 日期范围 "YYYYMMDD"
            progress_callback: 进度回调 fn(current, total)

        返回:
            dict[str, DataFrame]，获取失败的代码会被跳过
        """
        result = {}
        total = len(codes)
        for i, code in enumerate(codes):
            try:
                df = self.fetch_stock_daily(code, start_date, end_date)
                if df is not None and not df.empty:
                    result[code] = df
            except Exception:
                pass
            if progress_callback:
                progress_callback(i + 1, total)
            time.sleep(0.05)  # 避免请求过快
        return result

    def clear_cache(self):
        """清空全部缓存"""
        conn = sqlite3.connect(self.db_path)
        conn.execute("DELETE FROM cache")
        conn.commit()
        conn.close()
