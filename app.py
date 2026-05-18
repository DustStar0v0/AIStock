"""股票分析工作流 — Streamlit 界面。"""

from __future__ import annotations

import json
import os
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

from src.stock_data import fetch_stock_quote
from src.supabase_client import save_analysis
from src.workflow import analyze_stock

load_dotenv(Path(__file__).parent / ".env")

st.set_page_config(
    page_title="股票智能分析",
    page_icon="📈",
    layout="wide",
)

st.title("📈 股票智能分析工作流")
st.caption("LangChain + 阿里云通义千问 + 免费行情 API + Supabase")

if "quote" not in st.session_state:
    st.session_state.quote = None
if "analysis" not in st.session_state:
    st.session_state.analysis = None
if "saved_record" not in st.session_state:
    st.session_state.saved_record = None

col_input, col_info = st.columns([1, 2])

with col_input:
    symbol = st.text_input(
        "股票代码",
        placeholder="例如: 600519 / AAPL / 0700.HK",
        help="A 股 6 位数字；美股 ticker；港股如 0700.HK",
    )
    fetch_btn = st.button("获取行情", type="primary", use_container_width=True)

with col_info:
    if fetch_btn and symbol:
        with st.spinner("正在从免费 API 拉取行情…"):
            try:
                st.session_state.quote = fetch_stock_quote(symbol)
                st.session_state.analysis = None
                st.session_state.saved_record = None
                st.success(f"已获取 {st.session_state.quote.symbol} 行情")
            except Exception as e:
                st.error(f"获取行情失败: {e}")
    elif fetch_btn:
        st.warning("请输入股票代码")

quote = st.session_state.quote

if quote:
    st.subheader("行情快照")
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("代码", quote.symbol)
    m2.metric("名称", quote.name or "—")
    m3.metric("最新价", f"{quote.price:.2f}" if quote.price else "—")
    m4.metric(
        "涨跌幅",
        f"{quote.change_percent:.2f}%" if quote.change_percent is not None else "—",
    )
    with st.expander("完整行情 JSON"):
        st.json(quote.model_dump())

    st.divider()
    analyze_btn = st.button("🤖 AI 分析并保存到 Supabase", type="primary")

    if analyze_btn:
        if not os.getenv("DASHSCOPE_API_KEY"):
            st.error("请在 .env 中配置 DASHSCOPE_API_KEY")
        elif not os.getenv("SUPABASE_URL") or not os.getenv("SUPABASE_KEY"):
            st.error("请在 .env 中配置 SUPABASE_URL 和 SUPABASE_KEY")
        else:
            with st.spinner("LangChain 工作流运行中（通义千问分析）…"):
                try:
                    analysis = analyze_stock(quote)
                    st.session_state.analysis = analysis

                    record = save_analysis(quote, analysis)
                    st.session_state.saved_record = record
                    st.success("分析完成并已写入 Supabase")
                except Exception as e:
                    st.error(f"分析或保存失败: {e}")

    analysis = st.session_state.analysis
    if analysis:
        st.subheader("AI 分析结果（严格 JSON）")
        result_json = {
            "summary": analysis.summary,
            "sentiment": analysis.sentiment.value,
            "risk_level": analysis.risk_level.value,
        }
        st.json(result_json)

        sentiment_color = {
            "Bullish": "🟢",
            "Neutral": "🟡",
            "Bearish": "🔴",
        }
        st.markdown(
            f"**情绪** {sentiment_color.get(analysis.sentiment.value, '')} "
            f"`{analysis.sentiment.value}` &nbsp;|&nbsp; "
            f"**风险** `{analysis.risk_level.value}`"
        )
        st.info(analysis.summary)

    if st.session_state.saved_record:
        with st.expander("Supabase 写入记录"):
            st.json(st.session_state.saved_record)

with st.sidebar:
    st.header("配置检查")
    checks = {
        "DASHSCOPE_API_KEY": bool(os.getenv("DASHSCOPE_API_KEY")),
        "SUPABASE_URL": bool(os.getenv("SUPABASE_URL")),
        "SUPABASE_KEY": bool(os.getenv("SUPABASE_KEY")),
    }
    for name, ok in checks.items():
        st.write(f"{'✅' if ok else '❌'} {name}")

    st.divider()
    st.markdown(
        """
**使用步骤**
1. 复制 `.env.example` 为 `.env` 并填写密钥
2. 在 Supabase 执行 `supabase/schema.sql`
3. `pip install -r requirements.txt`
4. `streamlit run app.py`
        """
    )
