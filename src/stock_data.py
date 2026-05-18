"""通过免费数据源获取股票行情（A 股优先新浪/腾讯轻量接口，美股/港股用 yfinance）。"""

from __future__ import annotations

import re
import time
from typing import Any, Callable

import httpx

from src.models import StockQuote

_A_SHARE_PATTERN = re.compile(r"^(\d{6})(\.(SH|SZ|BJ))?$", re.IGNORECASE)

_HTTP_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    ),
    "Referer": "https://finance.sina.com.cn",
}

_MAX_RETRIES = 3
_RETRY_DELAY_SEC = 1.5


def _normalize_symbol(raw: str) -> str:
    return raw.strip().upper().replace(" ", "")


def _detect_market(symbol: str) -> str:
    if _A_SHARE_PATTERN.match(symbol):
        return "CN"
    if symbol.endswith(".HK") or (symbol.isdigit() and len(symbol) <= 5):
        return "HK"
    return "US"


def _cn_prefix(code: str) -> str:
    if code.startswith(("4", "8")):
        return "bj"
    if code.startswith(("5", "6", "9")):
        return "sh"
    return "sz"


def _cn_suffix(code: str) -> str:
    if code.startswith(("4", "8")):
        return ".BJ"
    if code.startswith(("5", "6", "9")):
        return ".SH"
    return ".SZ"


def _with_retry(fn: Callable[[], StockQuote], label: str) -> StockQuote:
    last_error: Exception | None = None
    for attempt in range(1, _MAX_RETRIES + 1):
        try:
            return fn()
        except Exception as exc:
            last_error = exc
            if attempt < _MAX_RETRIES:
                time.sleep(_RETRY_DELAY_SEC * attempt)
    raise RuntimeError(f"{label} 在 {_MAX_RETRIES} 次重试后仍失败: {last_error}") from last_error


def _fetch_cn_sina(code: str) -> StockQuote:
    """新浪财经单股接口（轻量，按股票请求）。"""
    prefix = _cn_prefix(code)
    url = f"https://hq.sinajs.cn/list={prefix}{code}"
    response = httpx.get(url, headers=_HTTP_HEADERS, timeout=20)
    response.raise_for_status()
    text = response.content.decode("gbk", errors="replace")

    match = re.search(r'"([^"]*)"', text)
    if not match or not match.group(1).strip():
        raise ValueError(f"新浪接口无数据: {code}")

    parts = match.group(1).split(",")
    if len(parts) < 10:
        raise ValueError(f"新浪返回格式异常: {code}")

    name = parts[0]
    open_price = _to_float(parts[1])
    prev_close = _to_float(parts[2])
    price = _to_float(parts[3])
    high = _to_float(parts[4])
    low = _to_float(parts[5])
    volume = _to_float(parts[8])
    amount = _to_float(parts[9])

    change_pct = None
    if price is not None and prev_close:
        change_pct = (price - prev_close) / prev_close * 100

    return StockQuote(
        symbol=f"{code}{_cn_suffix(code)}",
        market="CN",
        name=name,
        price=price,
        change_percent=change_pct,
        volume=volume,
        high_52w=None,
        low_52w=None,
        pe_ratio=None,
        extra={
            "数据源": "sina",
            "今开": open_price,
            "昨收": prev_close,
            "最高": high,
            "最低": low,
            "成交额": amount,
        },
    )


def _fetch_cn_tencent(code: str) -> StockQuote:
    """腾讯财经单股接口。"""
    prefix = _cn_prefix(code)
    url = f"https://qt.gtimg.cn/q={prefix}{code}"
    response = httpx.get(
        url,
        headers={**_HTTP_HEADERS, "Referer": "https://gu.qq.com"},
        timeout=20,
    )
    response.raise_for_status()
    text = response.content.decode("gbk", errors="replace")

    match = re.search(r'"([^"]*)"', text)
    if not match:
        raise ValueError(f"腾讯接口无数据: {code}")

    parts = match.group(1).split("~")
    if len(parts) < 7:
        raise ValueError(f"腾讯返回格式异常: {code}")

    name = parts[1]
    price = _to_float(parts[3])
    prev_close = _to_float(parts[4])
    open_price = _to_float(parts[5])
    volume = _to_float(parts[6])
    if volume is not None:
        volume *= 100  # 腾讯成交量单位为手

    change_pct = _to_float(parts[32]) if len(parts) > 32 else None
    if change_pct is None and price is not None and prev_close:
        change_pct = (price - prev_close) / prev_close * 100

    return StockQuote(
        symbol=f"{code}{_cn_suffix(code)}",
        market="CN",
        name=name,
        price=price,
        change_percent=change_pct,
        volume=volume,
        high_52w=None,
        low_52w=None,
        pe_ratio=None,
        extra={"数据源": "tencent", "今开": open_price, "昨收": prev_close},
    )


def _fetch_cn_akshare(code: str) -> StockQuote:
    """akshare 单股接口（备用，避免 stock_zh_a_spot_em 全市场拉取）。"""
    import akshare as ak

    info = ak.stock_individual_info_em(symbol=code)
    info_map = dict(zip(info["item"], info["value"]))

    hist = ak.stock_zh_a_hist(symbol=code, period="daily", adjust="qfq").tail(2)
    if hist.empty:
        raise ValueError(f"akshare 无历史行情: {code}")

    latest = hist.iloc[-1]
    price = _to_float(latest.get("收盘"))
    prev_close = _to_float(hist.iloc[-2]["收盘"]) if len(hist) >= 2 else None
    change_pct = None
    if price is not None and prev_close:
        change_pct = (price - prev_close) / prev_close * 100

    return StockQuote(
        symbol=f"{code}{_cn_suffix(code)}",
        market="CN",
        name=str(info_map.get("股票简称") or info_map.get("股票代码") or code),
        price=price,
        change_percent=change_pct,
        volume=_to_float(latest.get("成交量")),
        high_52w=None,
        low_52w=None,
        pe_ratio=_to_float(info_map.get("市盈率-动态") or info_map.get("市盈率")),
        extra={
            "数据源": "akshare",
            "今开": _to_float(latest.get("开盘")),
            "最高": _to_float(latest.get("最高")),
            "最低": _to_float(latest.get("最低")),
            "成交额": _to_float(latest.get("成交额")),
        },
    )


def _fetch_cn(code: str) -> StockQuote:
    """A 股多数据源回退：新浪 → 腾讯 → akshare。"""
    errors: list[str] = []
    for label, fetcher in (
        ("新浪财经", _fetch_cn_sina),
        ("腾讯财经", _fetch_cn_tencent),
        ("akshare", _fetch_cn_akshare),
    ):
        try:
            return _with_retry(lambda f=fetcher: f(code), label)
        except Exception as exc:
            errors.append(f"{label}: {exc}")

    raise RuntimeError("A 股行情获取失败，已尝试全部数据源。\n" + "\n".join(errors))


def _fetch_yfinance(symbol: str, market: str) -> StockQuote:
    import yfinance as yf

    def _load() -> StockQuote:
        ticker = yf.Ticker(symbol)
        hist = ticker.history(period="1mo")
        if hist.empty:
            raise ValueError(f"yfinance 无行情数据: {symbol}")

        price = float(hist["Close"].iloc[-1])
        change_pct = None
        if len(hist) >= 2:
            prev = float(hist["Close"].iloc[-2])
            if prev:
                change_pct = (price - prev) / prev * 100

        info = {}
        try:
            info = ticker.info or {}
        except Exception:
            pass

        return StockQuote(
            symbol=symbol,
            market=market,
            name=info.get("shortName") or info.get("longName"),
            price=price,
            change_percent=change_pct,
            volume=_to_float(info.get("volume")) or _to_float(hist["Volume"].iloc[-1]),
            high_52w=_to_float(info.get("fiftyTwoWeekHigh")),
            low_52w=_to_float(info.get("fiftyTwoWeekLow")),
            pe_ratio=_to_float(info.get("trailingPE")),
            extra={
                "数据源": "yfinance",
                "currency": info.get("currency"),
                "sector": info.get("sector"),
            },
        )

    return _with_retry(_load, "yfinance")


def _to_float(value: Any) -> float | None:
    if value is None or value == "" or value == "-":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def fetch_stock_quote(raw_symbol: str) -> StockQuote:
    """
    获取股票行情。

    示例：
    - A 股: 600519 / 600519.SH / 000001.SZ
    - 美股: AAPL / MSFT
    - 港股: 0700.HK
    """
    symbol = _normalize_symbol(raw_symbol)
    market = _detect_market(symbol)

    if market == "CN":
        base = symbol.split(".")[0]
        return _fetch_cn(base)

    if market == "HK" and not symbol.endswith(".HK"):
        symbol = f"{symbol.zfill(4)}.HK"

    return _fetch_yfinance(symbol, market)


def quote_to_prompt_text(quote: StockQuote) -> str:
    """将行情转为供大模型阅读的文本。"""
    lines = [
        f"股票代码: {quote.symbol}",
        f"市场: {quote.market}",
        f"名称: {quote.name or '未知'}",
        f"最新价: {quote.price}",
        f"涨跌幅(%): {quote.change_percent}",
        f"成交量: {quote.volume}",
        f"52周最高: {quote.high_52w}",
        f"52周最低: {quote.low_52w}",
        f"市盈率: {quote.pe_ratio}",
    ]
    if quote.extra:
        lines.append("其他指标: " + str(quote.extra))
    return "\n".join(lines)
