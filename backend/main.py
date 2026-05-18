from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from chain import fetch_stock_data, analyze_stock, get_history
import traceback

app = FastAPI(title="AI Stock Analyzer", version="1.0.0")

# CORS — allow all origins for development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class AnalysisResponse(BaseModel):
    stock_data: dict
    analysis: dict
    context_used: bool


@app.get("/api/stock/{ticker}")
async def get_stock(ticker: str):
    """Fetch real-time stock data."""
    try:
        data = fetch_stock_data(ticker)
        return {"success": True, "data": data}
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/analyze/{ticker}", response_model=AnalysisResponse)
async def analyze(ticker: str):
    """Run AI analysis with RAG workflow."""
    try:
        result = analyze_stock(ticker)
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Analysis failed: {str(e)}")


@app.get("/api/history")
async def history(limit: int = 20):
    """Get analysis history from Supabase."""
    try:
        data = get_history(limit)
        return {"success": True, "data": data}
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/health")
async def health():
    """Health check for Render."""
    return {"status": "ok"}
