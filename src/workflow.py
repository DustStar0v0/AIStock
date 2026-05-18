"""LangChain 工作流：行情文本 -> 通义千问 -> 结构化 JSON 分析。"""

from __future__ import annotations

import json
import os
import re

from langchain_community.chat_models import ChatTongyi
from langchain_core.output_parsers import PydanticOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnableLambda

from src.models import StockAnalysisResult, StockQuote
from src.stock_data import quote_to_prompt_text

SYSTEM_PROMPT = """你是一位专业的股票分析师。根据用户提供的实时行情数据，给出客观、审慎的投资分析。

你必须且只能输出一个 JSON 对象，不要包含 markdown 代码块或其它说明文字。JSON 字段要求：
- summary: 字符串，中文总结，100-300字
- sentiment: 只能是 "Bullish"、"Neutral"、"Bearish" 之一
- risk_level: 只能是 "Low"、"Medium"、"High" 之一

免责声明：分析仅供参考，不构成投资建议。"""

USER_TEMPLATE = """请分析以下股票行情数据：

{quote_text}

{format_instructions}"""


def _build_llm() -> ChatTongyi:
    api_key = os.getenv("DASHSCOPE_API_KEY")
    if not api_key:
        raise RuntimeError("请设置环境变量 DASHSCOPE_API_KEY（阿里云 DashScope API Key）")

    model = os.getenv("DASHSCOPE_MODEL", "qwen-plus")
    return ChatTongyi(
        model=model,
        dashscope_api_key=api_key,
        temperature=0.2,
        model_kwargs={"result_format": "message"},
    )


def _extract_json(text: str) -> dict:
    text = text.strip()
    fence = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", text)
    if fence:
        text = fence.group(1).strip()
    return json.loads(text)


def _parse_response(raw: str) -> StockAnalysisResult:
    parser = PydanticOutputParser(pydantic_object=StockAnalysisResult)
    try:
        data = _extract_json(raw)
        return StockAnalysisResult.model_validate(data)
    except Exception:
        return parser.parse(raw)


def build_analysis_chain():
    """构建 LangChain LCEL 链。"""
    parser = PydanticOutputParser(pydantic_object=StockAnalysisResult)
    prompt = ChatPromptTemplate.from_messages(
        [
            ("system", SYSTEM_PROMPT),
            ("human", USER_TEMPLATE),
        ]
    )
    llm = _build_llm()

    chain = (
        RunnableLambda(
            lambda quote: {
                "quote_text": quote_to_prompt_text(quote),
                "format_instructions": parser.get_format_instructions(),
            }
        )
        | prompt
        | llm
        | RunnableLambda(lambda msg: _parse_response(msg.content))
    )
    return chain


def analyze_stock(quote: StockQuote) -> StockAnalysisResult:
    """执行完整分析工作流。"""
    chain = build_analysis_chain()
    return chain.invoke(quote)
