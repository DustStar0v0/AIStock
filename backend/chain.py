import os
import json
import re
import time
import requests
from typing import List
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from langchain_chroma import Chroma
from langchain_core.embeddings import Embeddings
from supabase import create_client
from dashscope import TextEmbedding

load_dotenv()

DASHSCOPE_BASE_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1"
DASHSCOPE_API_KEY = os.getenv("DASHSCOPE_API_KEY")

# ── Custom DashScope Embeddings ─────────────────────────────────

class DashScopeEmbeddings(Embeddings):
    """LangChain-compatible embeddings using DashScope text-embedding-v4."""

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        embeddings = []
        for text in texts:
            resp = TextEmbedding.call(
                model="text-embedding-v4",
                input=text,
                api_key=DASHSCOPE_API_KEY,
            )
            if resp.status_code == 200:
                embeddings.append(resp.output["embeddings"][0]["embedding"])
            else:
                raise RuntimeError(f"Embedding failed: {resp.code} - {resp.message}")
        return embeddings

    def embed_query(self, text: str) -> List[float]:
        resp = TextEmbedding.call(
            model="text-embedding-v4",
            input=text,
            api_key=DASHSCOPE_API_KEY,
        )
        if resp.status_code == 200:
            return resp.output["embeddings"][0]["embedding"]
        raise RuntimeError(f"Embedding failed: {resp.code} - {resp.message}")

# LLM for analysis (qwen-plus, OpenAI-compatible mode)
llm = ChatOpenAI(
    model="qwen-plus",
    api_key=DASHSCOPE_API_KEY,
    base_url=DASHSCOPE_BASE_URL,
    temperature=0.3,
)

# Embedding model (text-embedding-v4 via DashScope native API)
embeddings = DashScopeEmbeddings()

# Chroma vector store
vectorstore = Chroma(
    collection_name="stock_analyses",
    embedding_function=embeddings,
    persist_directory="./chroma_db",
)

# Supabase client
supabase_url = os.getenv("SUPABASE_URL")
supabase_key = os.getenv("SUPABASE_KEY")
supabase = create_client(supabase_url, supabase_key) if supabase_url and "your_" not in supabase_url else None

# ── Stock Data Fetcher (Sina Finance API, free, no API key) ─────

def _parse_sina_ticker(ticker: str) -> str:
    """Convert user ticker to Sina API format.
    AAPL -> gb_aapl, 600519.SS -> sh600519, 000001.SZ -> sz000001
    """
    t = ticker.upper().strip()
    if t.endswith(".SS"):
        return "sh" + t.replace(".SS", "")
    if t.endswith(".SZ"):
        return "sz" + t.replace(".SZ", "")
    if t.endswith(".HK"):
        return "hk" + t.replace(".HK", "")
    if t.isdigit() and len(t) == 6:
        return ("sh" if t.startswith(("6", "9")) else "sz") + t
    return "gb_" + t.lower()


def fetch_stock_data(ticker: str) -> dict:
    """Fetch real-time stock data from Sina Finance (free, no API key needed)."""
    sina_code = _parse_sina_ticker(ticker)
    url = f"https://hq.sinajs.cn/list={sina_code}"
    headers = {
        "Referer": "https://finance.sina.com.cn",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    }
    resp = requests.get(url, headers=headers, timeout=10)
    resp.encoding = "gbk"

    if not resp.text or "FAILED" in resp.text:
        raise ValueError(f"No data found for ticker: {ticker}")

    match = re.search(r'"([^"]*)"', resp.text)
    if not match:
        raise ValueError(f"Cannot parse data for ticker: {ticker}")

    fields = match.group(1).split(",")

    if sina_code.startswith("gb_"):
        return _parse_us_stock(ticker, fields)
    elif sina_code.startswith(("sh", "sz")):
        return _parse_cn_stock(ticker, fields)
    elif sina_code.startswith("hk"):
        return _parse_hk_stock(ticker, fields)
    else:
        raise ValueError(f"Unsupported market for: {ticker}")


def _parse_us_stock(ticker: str, f: list) -> dict:
    """Sina US stock fields:
    [0]name [1]price [2]chg_pct [4]chg [5]open [6]high [7]low
    [8]prev_close [10]volume [12]mkt_cap [14]pe [25]52w_high (approx)
    """
    if len(f) < 11:
        raise ValueError(f"Incomplete data for {ticker}")
    price = float(f[1]) if f[1] else 0
    prev = float(f[8]) if f[8] else 0
    volume = float(f[10]) if len(f) > 10 and f[10] else 0
    mkt_cap = float(f[12]) if len(f) > 12 and f[12] else None
    pe = float(f[14]) if len(f) > 14 and f[14] and f[14] != "0.00" else None
    return {
        "ticker": ticker.upper(),
        "name": f[0],
        "price": price,
        "change": round(float(f[4]) if len(f) > 4 and f[4] else (price - prev if prev else 0), 2),
        "change_percent": round(float(f[2]) if f[2] else 0, 2),
        "volume": int(volume),
        "open": float(f[5]) if f[5] else 0,
        "high": float(f[6]) if f[6] else 0,
        "low": float(f[7]) if f[7] else 0,
        "prev_close": prev,
        "market_cap": mkt_cap,
        "pe_ratio": pe,
        "high_52w": None, "low_52w": None,
        "avg_volume_10d": None, "sector": "N/A", "industry": "N/A",
    }


def _parse_cn_stock(ticker: str, f: list) -> dict:
    if len(f) < 9:
        raise ValueError(f"Incomplete data for {ticker}")
    price = float(f[3]) if f[3] else 0
    prev = float(f[2]) if f[2] else 0
    change = price - prev if prev else 0
    return {
        "ticker": ticker.upper(),
        "name": f[0],
        "price": price,
        "change": round(change, 2),
        "change_percent": round(change / prev * 100 if prev else 0, 2),
        "volume": int(f[8]) if f[8] else 0,
        "open": float(f[1]) if f[1] else 0,
        "high": float(f[4]) if f[4] else 0,
        "low": float(f[5]) if f[5] else 0,
        "prev_close": prev,
        "market_cap": None, "pe_ratio": None,
        "high_52w": None, "low_52w": None,
        "avg_volume_10d": None, "sector": "N/A", "industry": "N/A",
    }


def _parse_hk_stock(ticker: str, f: list) -> dict:
    if len(f) < 9:
        raise ValueError(f"Incomplete data for {ticker}")
    price = float(f[6]) if len(f) > 6 and f[6] else 0
    prev = float(f[3]) if len(f) > 3 and f[3] else 0
    change = price - prev if prev else 0
    return {
        "ticker": ticker.upper(),
        "name": f[1] if len(f) > 1 else ticker,
        "price": price,
        "change": round(change, 2),
        "change_percent": round(change / prev * 100 if prev else 0, 2),
        "volume": int(f[8]) if len(f) > 8 and f[8] else 0,
        "open": float(f[2]) if len(f) > 2 and f[2] else 0,
        "high": float(f[4]) if len(f) > 4 and f[4] else 0,
        "low": float(f[5]) if len(f) > 5 and f[5] else 0,
        "prev_close": prev,
        "market_cap": None, "pe_ratio": None,
        "high_52w": None, "low_52w": None,
        "avg_volume_10d": None, "sector": "N/A", "industry": "N/A",
    }


def format_stock_for_prompt(data: dict) -> str:
    """Format stock data as readable text for the LLM prompt."""
    def n(key, fmt="{}"):
        v = data.get(key)
        if v is None:
            return "N/A"
        return fmt.format(v)
    return f"""
Ticker: {data['ticker']} ({data['name']})
Current Price: ${data['price']}
Change: {n('change', '{:+.2f}')} ({n('change_percent', '{:+.2f}')}%)
Volume: {n('volume', '{:,}')}
Open: ${data.get('open', 'N/A')}
High: ${data.get('high', 'N/A')}
Low: ${data.get('low', 'N/A')}
Prev Close: ${data.get('prev_close', 'N/A')}
Market Cap: {n('market_cap', '${:,.0f}')}
P/E Ratio: {n('pe_ratio', '{:.2f}')}
Sector: {data.get('sector', 'N/A')}
Industry: {data.get('industry', 'N/A')}
"""

# ── LangChain RAG Workflow ────────────────────────────────────────

SYSTEM_PROMPT = """你是一名专业的股票市场分析师，精通技术分析和基本面分析。

严格规则 — 必须逐条遵守：
1. 只输出一个合法的 JSON 对象，JSON 前后不能有任何文字。
2. 第一个字符必须是 '{{'，最后一个字符必须是 '}}'。
3. 不要用 ```json``` 代码块包裹，不要加任何 markdown 格式。
4. 整个响应必须能被 JSON.parse() 或 json.loads() 直接解析。

JSON 结构（严格使用以下 key，不允许增减字段）：
{{
  "summary": "2-3句话的中文分析总结，包含关键技术面和基本面观察",
  "sentiment": "Bullish / Neutral / Bearish",
  "risk_level": "Low / Medium / High"
}}

历史相似分析上下文（用于参考）：
{context}

当前股票数据：
{stock_text}

再次强调：只输出 JSON，不要有任何多余内容。"""


def extract_json(text: str) -> dict:
    """Robust JSON extraction from LLM response — handles markdown fences and stray text."""
    text = text.strip()
    # Try direct parse first
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    # Try extracting from ```json ... ``` fences
    match = re.search(r'```(?:json)?\s*\n?(.*?)\n?```', text, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(1).strip())
        except json.JSONDecodeError:
            pass
    # Try finding first { to last }
    match = re.search(r'\{.*\}', text, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError:
            pass
    raise ValueError(f"Failed to extract valid JSON from LLM response: {text[:200]}...")


def analyze_stock(ticker: str) -> dict:
    """Run the full RAG analysis workflow for a given stock ticker."""
    # Step 1: Fetch stock data
    stock_data = fetch_stock_data(ticker)
    stock_text = format_stock_for_prompt(stock_data)

    # Step 2: Retrieve similar past analyses from Chroma
    has_context = False
    try:
        results = vectorstore.similarity_search(stock_text, k=3)
        context = "\n".join([r.page_content for r in results]) if results else "No previous analyses found."
        has_context = bool(results)
    except Exception:
        context = "No previous analyses found."

    # Step 3: Build prompt and call LLM
    prompt_text = SYSTEM_PROMPT.format(context=context, stock_text=stock_text)
    response = llm.invoke(prompt_text)
    raw_output = response.content.strip()

    # Step 4: Parse JSON
    analysis = extract_json(raw_output)
    analysis["ticker"] = ticker.upper()

    # Step 5: Store analysis embedding in Chroma for future RAG
    analysis_text = f"Ticker: {ticker.upper()} | Sentiment: {analysis.get('sentiment')} | Risk: {analysis.get('risk_level')} | Summary: {analysis.get('summary')}"
    vectorstore.add_texts([analysis_text], metadatas=[{"ticker": ticker.upper()}])

    # Step 6: Save to Supabase
    if supabase:
        try:
            supabase.table("analyses").insert({
                "ticker": ticker.upper(),
                "stock_data": json.dumps(stock_data, default=str),
                "analysis": json.dumps(analysis),
            }).execute()
        except Exception as e:
            print(f"Supabase insert error: {e}")

    return {"stock_data": stock_data, "analysis": analysis, "context_used": has_context}


def get_history(limit: int = 20) -> list:
    """Fetch recent analysis history from Supabase."""
    if not supabase:
        return []
    try:
        result = supabase.table("analyses").select("*").order("created_at", desc=True).limit(limit).execute()
        return result.data or []
    except Exception as e:
        print(f"Supabase query error: {e}")
        return []
