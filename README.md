# AI Stock Analyzer

全栈 AI 股票分析应用 —— 输入股票代码，获取实时行情，调用 LLM (阿里百炼 DashScope) 进行分析，结果存入 Supabase。

## 在线访问

> **Render 部署地址**：`https://ai-stock-analyzer-xxxx.onrender.com`

## 技术栈

| 层级 | 技术 | 说明 |
|------|------|------|
| 前端 | React 18 + Vite | 单页应用，5个组件 |
| 后端 | Python FastAPI | RESTful API，3个端点 |
| AI框架 | LangChain | RAG 工作流 + Chroma 向量存储 |
| LLM | 阿里百炼 DashScope (qwen-plus) | OpenAI 兼容模式调用 |
| Embedding | text-embedding-v4 | 向量化历史分析用于 RAG |
| 行情数据 | 新浪财经 API | 免费、无需 API Key，支持美股/A股/港股 |
| 数据库 | Supabase (PostgreSQL) | 持久化存储分析记录 |
| 部署 | Render.com | 免费层 Web Service |

## 项目结构

```
AIstock/
├── backend/
│   ├── main.py              # FastAPI 入口（3个API端点）
│   ├── chain.py             # LangChain RAG 工作流 + 数据获取 + LLM调用
│   ├── requirements.txt     # Python 依赖
│   └── .env                 # 环境变量（gitignored）
├── frontend/
│   ├── src/
│   │   ├── App.jsx          # 主组件（状态管理）
│   │   ├── App.css          # 全局样式
│   │   ├── main.jsx         # React 入口
│   │   └── components/
│   │       ├── SearchBar.jsx    # 搜索输入框
│   │       ├── StockCard.jsx    # 股票数据卡片
│   │       ├── AnalysisCard.jsx # AI 分析结果卡片
│   │       └── HistoryList.jsx  # 历史分析记录表
│   ├── index.html
│   ├── package.json
│   └── vite.config.js
└── README.md
```

## 本地运行

### 1. 环境变量
在 `backend/.env` 中配置：
```env
DASHSCOPE_API_KEY=sk-your-key-here
SUPABASE_URL=https://xxxxx.supabase.co
SUPABASE_KEY=your-anon-key
```

### 2. 后端
```bash
cd backend
pip install -r requirements.txt
uvicorn main:app --reload --port 8001
```

### 3. 前端
```bash
cd frontend
npm install
npm run dev
```
访问 `http://localhost:3000`

## API 端点

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/stock/{ticker}` | 获取实时股票行情（美股/A股/港股） |
| POST | `/api/analyze/{ticker}` | 运行 LangChain RAG 分析 |
| GET | `/api/history` | 查询 Supabase 历史分析记录 |
| GET | `/api/health` | 健康检查 |

---

## Prompt 设计：强制 LLM 输出严格 JSON

### 核心挑战
LLM 天然倾向于在 JSON 前后添加解释文字、用 markdown 代码块包裹，导致 `json.loads()` 解析失败。

### 解决方案：双层约束

**第一层：系统提示词（Prompt Engineering）**

```python
SYSTEM_PROMPT = """你是一名专业的股票市场分析师，精通技术分析和基本面分析。

严格规则 — 必须逐条遵守：
1. 只输出一个合法的 JSON 对象，JSON 前后不能有任何文字。
2. 第一个字符必须是 '{'，最后一个字符必须是 '}'。
3. 不要用 ```json``` 代码块包裹，不要加任何 markdown 格式。
4. 整个响应必须能被 JSON.parse() 或 json.loads() 直接解析。

JSON 结构（严格使用以下 key，不允许增减字段）：
{
  "summary": "2-3句话的中文分析总结，包含关键技术面和基本面观察",
  "sentiment": "Bullish / Neutral / Bearish",
  "risk_level": "Low / Medium / High"
}

当前股票数据：
{stock_text}

再次强调：只输出 JSON，不要有任何多余内容。"""
```

**关键技巧**：
- 明确说 "第一个字符必须是 `{`，最后一个字符必须是 `}`" —— 防止模型输出前缀/后缀文字
- 用 "不要用 ```json``` 代码块包裹" —— 防止 markdown 格式
- 用 "不允许增减字段" —— 防止模型自由发挥加字段
- 结尾再次强调 —— 防止模型"遗忘"约束

**第二层：代码防御（Robust JSON Extraction）**

```python
def extract_json(text: str) -> dict:
    """多层兜底：直接解析 → 提取fence → 正则匹配"""
    text = text.strip()
    # 1. 直接解析
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    # 2. 提取 ```json ... ``` 代码块
    match = re.search(r'```(?:json)?\s*\n?(.*?)\n?```', text, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(1).strip())
        except json.JSONDecodeError:
            pass
    # 3. 正则找到第一个 { 到最后一个 }
    match = re.search(r'\{.*\}', text, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError:
            pass
    raise ValueError(f"Failed to extract valid JSON from LLM response")
```

### 效果验证

实际 LLM 返回示例：
```json
{
  "summary": "苹果股价单日下跌1.33%，最低触及$296.01，逼近关键支撑位；当前市盈率37.35，估值偏高，市场情绪趋于谨慎。技术面呈现短期承压格局，关注$295支撑位和成交量变化。",
  "sentiment": "Neutral",
  "risk_level": "Medium"
}
```
✅ 纯 JSON，无多余文字，可直接 `json.loads()` 解析。

---

## Debug 记录：AI 辅助解决技术问题

### 问题：Yahoo Finance API 429 限流导致数据获取失败

**现象**
```
429 Client Error: Too Many Requests for url: https://query2.finance.yahoo.com/...
JSONDecodeError: Expecting value: line 1 column 1 (char 0)
```

`yfinance` 库调用 Yahoo Finance 公开 API 时被限流，返回 HTML 错误页面而非 JSON，导致整个应用无法获取股票数据。

**诊断过程**
1. 直接运行 Python 测试脚本，打印完整异常堆栈
2. 发现 Yahoo Finance 返回 `429 Too Many Requests`，且 `yfinance` 的 `stock.info` 在遇到非 JSON 响应时抛出 `JSONDecodeError`
3. 尝试加重试机制、添加自定义 User-Agent、使用 `requests-cache` 缓存，均无效（IP 级别封禁）
4. 使用 Claude Code 的 WebSearch 工具搜索 "免费股票行情API 无需API密钥"，发现**新浪财经公开接口**（`hq.sinajs.cn`）完全免费、无需 API Key、支持美股/A股/港股

**解决方案**
将数据源从 `yfinance`（Yahoo）切换为新浪财经 HTTP API：

```python
def fetch_stock_data(ticker: str) -> dict:
    sina_code = _parse_sina_ticker(ticker)  # AAPL → gb_aapl
    url = f"https://hq.sinajs.cn/list={sina_code}"
    headers = {"Referer": "https://finance.sina.com.cn", "User-Agent": "Mozilla/5.0"}
    resp = requests.get(url, headers=headers, timeout=10)
    resp.encoding = "gbk"
    # 解析 var hq_str_xxx="字段1,字段2,...";
    ...
```

**效果**：新浪 API 不限流、响应时间 < 500ms、覆盖美股/A股/港股三大市场。

### 问题：DashScope Embedding API 调用报 400 错误

**现象**
```
openai.BadRequestError: Error code: 400 - {'error': {'message': 
'<400> InternalError.Algo.InvalidParameter: contents is neither str nor list of str.: input.contents'}}
```

**根因**
LangChain 的 `OpenAIEmbeddings` 使用 OpenAI 格式发送 embedding 请求，但 DashScope 的 text-embedding-v4 接口（兼容模式下）对 `input` 参数格式有不同要求。

**解决方案**
使用 DashScope 原生 SDK (`dashscope.TextEmbedding`) 创建自定义 LangChain Embeddings 类：

```python
class DashScopeEmbeddings(Embeddings):
    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        embeddings = []
        for text in texts:
            resp = TextEmbedding.call(model="text-embedding-v4", input=text, ...)
            embeddings.append(resp.output["embeddings"][0]["embedding"])
        return embeddings
```

**效果**：embedding 正常工作，RAG 功能恢复，Chroma 向量存储正常持久化。

### 经验总结
1. **免费 API 的可靠性**：第三方封装库（如 yfinance）随时可能因上游变更或限流而失效，直接使用源头 HTTP API 更可控。
2. **兼容模式不等于完全兼容**：DashScope 的 OpenAI 兼容模式在 Chat API 上表现完美，但在 Embedding API 上有细微差异，需使用原生 SDK。
3. **AI 编码助手的最佳实践**：给出具体的错误信息和堆栈，让 AI 工具精确诊断问题，比模糊描述有效 10 倍。

---

## 环境变量

| 变量 | 说明 |
|------|------|
| `DASHSCOPE_API_KEY` | 阿里百炼 API Key |
| `SUPABASE_URL` | Supabase 项目 URL |
| `SUPABASE_KEY` | Supabase anon key |

## 数据库 Schema (Supabase)

```sql
CREATE TABLE analyses (
  id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  ticker TEXT NOT NULL,
  stock_data JSONB NOT NULL,
  analysis JSONB NOT NULL,
  created_at TIMESTAMPTZ DEFAULT NOW()
);
```

## 支持的股票市场

| 市场 | 示例 | 格式 |
|------|------|------|
| 美股 | AAPL, TSLA, MSFT | 直接输入代码 |
| A股（上海） | 600519, 601318 | 6位数字（6/9开头） |
| A股（深圳） | 000001, 002594 | 6位数字（0/3开头） |
| A股（Yahoo格式） | 600519.SS, 000001.SZ | 带后缀 |
| 港股 | 00700.HK, 09988.HK | 带 .HK 后缀 |

## License

MIT
