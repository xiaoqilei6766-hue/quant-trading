"""量化交易平台全局配置"""

import os
from pathlib import Path

# 项目路径
PROJECT_DIR = Path(__file__).parent
DATA_DIR = PROJECT_DIR / "data"
CACHE_DIR = DATA_DIR / "cache"
RESULTS_DIR = DATA_DIR / "results"
DB_PATH = CACHE_DIR / "cache.db"

# 确保目录存在
CACHE_DIR.mkdir(parents=True, exist_ok=True)
RESULTS_DIR.mkdir(parents=True, exist_ok=True)

# 交易参数（A 股默认）
COMMISSION_RATE = 0.0003     # 佣金费率：万三
MIN_COMMISSION = 5.0         # 最低佣金：5 元
STAMP_TAX_RATE = 0.001       # 印花税：千一（仅卖出）
SLIPPAGE = 0.002             # 滑点：0.2%

# A 股规则
LOT_SIZE = 100               # 买入最小单位：100 股（1 手）
PRICE_LIMIT = 0.10           # 涨跌停幅度：10%（创业板/科创板 20%，简化用 10%）

# 回测默认参数
DEFAULT_START_DATE = "20230101"
DEFAULT_END_DATE = "20241231"
DEFAULT_CAPITAL = 100000.0   # 初始资金 10 万
RISK_FREE_RATE = 0.03        # 无风险利率（年化）
BENCHMARK_CODE = "000300"    # 基准：沪深 300 指数

# 缓存过期时间（秒）
CACHE_TTL = 3600             # 1 小时

# 模拟交易
PAPER_PORTFOLIO_PATH = DATA_DIR / "paper_portfolio.json"

# 风控默认参数
MAX_SINGLE_POSITION_PCT = 0.20   # 单只股票最大仓位占比（20%）
MAX_TOTAL_POSITIONS = 10         # 最大持仓数量
DAILY_MAX_LOSS_PCT = 0.05        # 单日最大亏损比例（5%）
MAX_TOTAL_POSITION_PCT = 0.80    # 总持仓最大占比（80%）

# 自动交易参数
AUTO_TRADE_DEFAULT_SHARES = 100  # 默认买入股数（1 手）
