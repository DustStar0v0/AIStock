"""将分析结果持久化到 Supabase（stock_info + stock_analysis 表）。"""

from __future__ import annotations

import os
from typing import Any

from supabase import Client, create_client

from src.models import StockAnalysisResult, StockQuote


def _get_client() -> Client:
    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_KEY")
    if not url or not key:
        raise RuntimeError("请设置 SUPABASE_URL 和 SUPABASE_KEY 环境变量")
    return create_client(url, key)


def save_analysis(
    quote: StockQuote,
    analysis: StockAnalysisResult,
) -> dict[str, Any]:
    client = _get_client()
    stock_code = quote.symbol

    client.table("stock_info").upsert(
        {
            "stock_code": stock_code,
            "stock_name": quote.name or stock_code,
            "market": quote.market,
        }
    ).execute()

    payload = {
        "stock_code": stock_code,
        "raw_market_data": quote.model_dump(),
        "analysis_summary": analysis.summary,
        "sentiment": analysis.sentiment.value,
        "risk_level": analysis.risk_level.value,
        "model_raw_output": analysis.model_dump(),
    }
    response = client.table("stock_analysis").insert(payload).execute()
    if not response.data:
        raise RuntimeError("Supabase 插入失败，请检查 RLS 策略是否已初始化")
    return response.data[0]
