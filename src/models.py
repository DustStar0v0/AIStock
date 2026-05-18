from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class Sentiment(str, Enum):
    BULLISH = "Bullish"
    NEUTRAL = "Neutral"
    BEARISH = "Bearish"


class RiskLevel(str, Enum):
    LOW = "Low"
    MEDIUM = "Medium"
    HIGH = "High"


class StockAnalysisResult(BaseModel):
    """大模型必须严格返回的 JSON 结构。"""

    summary: str = Field(description="对当前行情与趋势的简明总结，中文，100-300字")
    sentiment: Sentiment = Field(description="市场情绪：Bullish / Neutral / Bearish")
    risk_level: RiskLevel = Field(description="投资风险等级：Low / Medium / High")


class StockQuote(BaseModel):
    symbol: str
    market: str
    name: str | None = None
    price: float | None = None
    change_percent: float | None = None
    volume: float | None = None
    high_52w: float | None = None
    low_52w: float | None = None
    pe_ratio: float | None = None
    extra: dict[str, Any] = Field(default_factory=dict)
