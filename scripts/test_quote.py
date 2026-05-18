from src.stock_data import fetch_stock_quote

for code in ("600519", "000001", "AAPL"):
    q = fetch_stock_quote(code)
    print(code, "->", q.symbol, q.name, q.price, f"{q.change_percent:.2f}%")
