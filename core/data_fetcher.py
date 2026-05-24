"""AkShare 数据获取 + SQLite 本地缓存"""

import json
import re
import sqlite3
import time
import urllib.request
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
            DataFrame，含 代码、名称、最新价、涨跌幅、涨跌额、昨收、成交量、成交额 等
        """
        import akshare as ak

        cache_key = "stock_list:all"
        cached = self._get_cache(cache_key)
        if cached is not None:
            return cached

        # — 数据源优先级：腾讯（字段全：含 市盈率-动态、总市值）→ 新浪备用
        last_error = None
        try:
            df = self._fetch_stock_list_via_tencent()
            if df is not None and not df.empty:
                self._set_cache(cache_key, df)
                return df
        except Exception as e:
            last_error = e

        # 新浪备用
        for attempt in range(3):
            try:
                df = ak.stock_zh_a_spot()
                if df is not None and not df.empty:
                    self._set_cache(cache_key, df)
                    return df
            except Exception as e:
                last_error = e
                time.sleep(1.5 * (attempt + 1))

        raise RuntimeError(
            f"无法获取股票列表，请检查网络连接。{last_error}"
        )

    def _fetch_stock_list_via_tencent(self) -> pd.DataFrame:
        """腾讯数据源：`stock_info_a_code_name` 获取代码列表 + `qt.gtimg.cn` 获取实时行情"""
        import akshare as ak

        # 1. 获取全量代码列表
        code_df = ak.stock_info_a_code_name()
        all_codes = code_df["code"].tolist()
        name_map = dict(zip(code_df["code"], code_df["name"]))

        # 2. 代码转 Tencent 格式
        #   sh: 6xxxxx（上海主板/科创板）
        #   sz: 0xxxxx, 3xxxxx（深圳主板/创业板）
        #   bj: 92xxxx, 8xxxxx, 4xxxxx（北交所/三板）
        def _to_tx_code(c: str) -> str:
            c = c.strip()
            if c.startswith("6"):
                return f"sh{c}"
            elif c.startswith(("0", "3")):
                return f"sz{c}"
            return f"bj{c}"

        # 3. 分批获取实时行情
        records = []
        batch_size = 500
        for i in range(0, len(all_codes), batch_size):
            batch = all_codes[i : i + batch_size]
            tx_codes = [_to_tx_code(c) for c in batch]
            url = "http://qt.gtimg.cn/q=" + ",".join(tx_codes)
            try:
                req = urllib.request.Request(url)
                with urllib.request.urlopen(req, timeout=15) as resp:
                    raw = resp.read().decode("gbk")
            except Exception:
                continue

            for line in raw.strip().split("\n"):
                line = line.strip()
                if not line:
                    continue
                m = re.match(r'v_\w+="(.+)"\s*;?', line)
                if not m:
                    continue
                fields = m.group(1).split("~")
                if len(fields) < 40:
                    continue
                code = fields[2]
                try:
                    price = float(fields[3])
                except (ValueError, TypeError):
                    price = 0.0
                if price <= 0:
                    continue

                try:
                    prev_close = float(fields[4])
                except (ValueError, TypeError):
                    prev_close = price
                change = price - prev_close
                change_pct = change / prev_close * 100 if prev_close > 0 else 0.0

                records.append({
                    "代码": code,
                    "名称": name_map.get(code, fields[1]),
                    "最新价": price,
                    "涨跌额": round(change, 2),
                    "涨跌幅": round(change_pct, 2),
                    "昨收": prev_close,
                    "今开": float(fields[5]) if fields[5] else prev_close,
                    "最高": float(fields[33]) if fields[33] else price,
                    "最低": float(fields[34]) if fields[34] else price,
                    "成交量": int(float(fields[6]) * 100),  # 腾讯单位是手（100 股）
                    "成交额": float(fields[37]) * 10000 if fields[37] else 0.0,  # 腾讯单位是万元
                    "市盈率-动态": float(fields[39]) if fields[39] else None,  # 腾讯字段 39 = 市盈率
                    "总市值": (
                        float(fields[73]) * price if fields[73] else None
                    ),  # 腾讯字段 73 = 总股本，总市值 = 总股本 × 股价
                })

        if not records:
            raise RuntimeError("腾讯备用数据源无有效数据")

        return pd.DataFrame(records)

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
