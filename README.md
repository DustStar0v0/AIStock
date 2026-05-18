# 股票智能分析工作流

基于 **LangChain** 编排，调用 **阿里云通义千问（DashScope）** 分析股票行情，并将结构化结果写入 **Supabase**。

## 功能

1. 输入股票代码，通过免费 API 获取实时/准实时行情
2. 点击「AI 分析」按钮，触发 LangChain 工作流
3. 大模型**严格返回 JSON**：
   - `summary` — 中文总结
   - `sentiment` — `Bullish` / `Neutral` / `Bearish`
   - `risk_level` — `Low` / `Medium` / `High`
4. 自动将分析结果存入 Supabase `stock_info` + `stock_analysis` 表

## 数据源

| 市场 | 代码示例 | 免费 API |
|------|----------|----------|
| A 股 | `600519`、`000001.SZ` | [akshare](https://github.com/akfamily/akshare) |
| 美股 | `AAPL`、`MSFT` | [yfinance](https://github.com/ranaroussi/yfinance) |
| 港股 | `0700.HK` | yfinance |

## 快速开始

### 1. 环境

```bash
cd stock-langchain-analyzer
python -m venv .venv
.venv\Scripts\activate   # Windows
pip install -r requirements.txt
```

### 2. 配置密钥

```bash
copy .env.example .env
```

编辑 `.env`：

- `DASHSCOPE_API_KEY` — [阿里云 DashScope 控制台](https://dashscope.console.aliyun.com/)
- `SUPABASE_URL` / `SUPABASE_KEY` — [Supabase 项目设置](https://supabase.com/dashboard) → API

### 3. 初始化 Supabase

项目已关联：`https://hifbaiozkxktwtlrfmzi.supabase.co`

**表结构（已存在）**

| 表 | 说明 |
|----|------|
| `stock_info` | 股票代码、名称、市场 |
| `stock_analysis` | AI 分析结果（外键 `stock_code`） |

**还需执行一次 RLS 策略**（否则 anon 无法写入）：

在 [SQL Editor](https://supabase.com/dashboard/project/hifbaiozkxktwtlrfmzi/sql/new) 中执行：

[`supabase/migrations/20260518000000_init_rls_policies.sql`](supabase/migrations/20260518000000_init_rls_policies.sql)

或使用数据库连接串：

```bash
# .env 中配置 DATABASE_URL 后
pip install psycopg2-binary
python scripts/init_supabase.py
```

### 4. 启动

```bash
streamlit run app.py
```

浏览器打开 `http://localhost:8501`。

## 项目结构

```
stock-langchain-analyzer/
├── app.py                 # Streamlit UI
├── src/
│   ├── models.py          # Pydantic 结构化输出 schema
│   ├── stock_data.py      # 免费行情 API
│   ├── workflow.py        # LangChain LCEL 链 + ChatTongyi
│   └── supabase_client.py # 持久化
├── supabase/schema.sql
└── requirements.txt
```

## LangChain 工作流说明

`src/workflow.py` 中的链：

```
StockQuote → 格式化行情文本 → ChatPromptTemplate → ChatTongyi → JSON 解析 → StockAnalysisResult
```

使用 `PydanticOutputParser` + 自定义 JSON 提取，确保输出符合 schema；`sentiment` 与 `risk_level` 在数据库层也有 CHECK 约束。

## 免责声明

本项目仅供学习与技术演示，AI 分析不构成任何投资建议。
