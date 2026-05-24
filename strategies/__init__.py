from .ma_crossover import MACrossoverStrategy
from .macd_strategy import MACDStrategy
from .rsi_strategy import RSIStrategy
from .bollinger_strategy import BollingerStrategy
from .multi_factor import MultiFactorStrategy

STRATEGIES = {
    "均线交叉": MACrossoverStrategy,
    "MACD": MACDStrategy,
    "RSI": RSIStrategy,
    "布林带": BollingerStrategy,
    "多因子": MultiFactorStrategy,
}

__all__ = [
    "MACrossoverStrategy",
    "MACDStrategy",
    "RSIStrategy",
    "BollingerStrategy",
    "MultiFactorStrategy",
    "STRATEGIES",
]
