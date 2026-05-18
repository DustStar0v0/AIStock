import { useEffect } from 'react'

export default function HistoryList({ data, onLoad }) {
  useEffect(() => {
    onLoad()
  }, [])

  if (!data || data.length === 0) {
    return (
      <div className="history-section">
        <h3>Analysis History</h3>
        <p className="empty-hint">No analyses yet. Search a ticker and click "AI Analyze" to start.</p>
      </div>
    )
  }

  const parseAnalysis = (raw) => {
    try {
      return typeof raw === 'string' ? JSON.parse(raw) : raw
    } catch {
      return null
    }
  }

  return (
    <div className="history-section">
      <h3>Analysis History</h3>
      <div className="history-table-wrap">
        <table className="history-table">
          <thead>
            <tr>
              <th>Ticker</th>
              <th>Sentiment</th>
              <th>Risk</th>
              <th>Summary</th>
              <th>Time</th>
            </tr>
          </thead>
          <tbody>
            {data.map((row) => {
              const analysis = parseAnalysis(row.analysis)
              return (
                <tr key={row.id}>
                  <td className="ticker-cell">{row.ticker}</td>
                  <td>{analysis?.sentiment || '-'}</td>
                  <td>{analysis?.risk_level || '-'}</td>
                  <td className="summary-cell">
                    {analysis?.summary
                      ? analysis.summary.length > 80
                        ? analysis.summary.slice(0, 80) + '...'
                        : analysis.summary
                      : '-'}
                  </td>
                  <td className="time-cell">
                    {new Date(row.created_at).toLocaleString('zh-CN')}
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
    </div>
  )
}
