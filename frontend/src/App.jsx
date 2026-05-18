import { useState } from 'react'
import SearchBar from './components/SearchBar'
import StockCard from './components/StockCard'
import AnalysisCard from './components/AnalysisCard'
import HistoryList from './components/HistoryList'

const API_BASE = '/api'

export default function App() {
  const [ticker, setTicker] = useState('')
  const [stockData, setStockData] = useState(null)
  const [analysis, setAnalysis] = useState(null)
  const [history, setHistory] = useState([])
  const [loading, setLoading] = useState(false)
  const [analyzing, setAnalyzing] = useState(false)
  const [error, setError] = useState('')

  const handleSearch = async (symbol) => {
    const t = symbol.trim().toUpperCase()
    if (!t) return
    setTicker(t)
    setError('')
    setAnalysis(null)
    setLoading(true)
    try {
      const res = await fetch(`${API_BASE}/stock/${t}`)
      if (!res.ok) {
        const err = await res.json()
        throw new Error(err.detail || 'Failed to fetch stock data')
      }
      const json = await res.json()
      setStockData(json.data)
    } catch (e) {
      setError(e.message)
      setStockData(null)
    } finally {
      setLoading(false)
    }
  }

  const handleAnalyze = async () => {
    if (!ticker) return
    setAnalyzing(true)
    setError('')
    try {
      const res = await fetch(`${API_BASE}/analyze/${ticker}`, { method: 'POST' })
      if (!res.ok) {
        const err = await res.json()
        throw new Error(err.detail || 'Analysis failed')
      }
      const json = await res.json()
      setAnalysis(json.analysis)
      loadHistory()
    } catch (e) {
      setError(e.message)
    } finally {
      setAnalyzing(false)
    }
  }

  const loadHistory = async () => {
    try {
      const res = await fetch(`${API_BASE}/history`)
      const json = await res.json()
      if (json.success) setHistory(json.data)
    } catch (e) {
      // silently fail
    }
  }

  return (
    <div className="app">
      <header className="header">
        <h1>AI Stock Analyzer</h1>
        <p className="subtitle">LLM-powered stock analysis with RAG</p>
      </header>

      <SearchBar onSearch={handleSearch} loading={loading} />

      {error && <div className="error-banner">{error}</div>}

      {stockData && (
        <div className="results">
          <StockCard data={stockData} />
          <button
            className="analyze-btn"
            onClick={handleAnalyze}
            disabled={analyzing}
          >
            {analyzing ? 'Analyzing...' : 'AI Analyze'}
          </button>
          {analysis && <AnalysisCard analysis={analysis} />}
        </div>
      )}

      <HistoryList data={history} onLoad={loadHistory} />
    </div>
  )
}
