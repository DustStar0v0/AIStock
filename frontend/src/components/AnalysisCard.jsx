const SENTIMENT_COLORS = {
  Bullish: { bg: '#e6f9ed', text: '#0d7d3e', icon: '' },
  Neutral: { bg: '#fef3e2', text: '#b8760a', icon: '' },
  Bearish: { bg: '#fde8e8', text: '#c41e3a', icon: '' },
}

const RISK_COLORS = {
  Low: '#0d7d3e',
  Medium: '#b8760a',
  High: '#c41e3a',
}

export default function AnalysisCard({ analysis }) {
  const sentimentStyle = SENTIMENT_COLORS[analysis.sentiment] || SENTIMENT_COLORS.Neutral

  return (
    <div className="analysis-card">
      <h3>AI Analysis Result</h3>

      <div className="analysis-badges">
        <span
          className="badge sentiment-badge"
          style={{ background: sentimentStyle.bg, color: sentimentStyle.text }}
        >
          {analysis.sentiment}
        </span>
        <span
          className="badge risk-badge"
          style={{
            background: '#fff',
            color: RISK_COLORS[analysis.risk_level] || '#666',
            border: `2px solid ${RISK_COLORS[analysis.risk_level] || '#666'}`,
          }}
        >
          Risk: {analysis.risk_level}
        </span>
      </div>

      <div className="analysis-summary">
        <h4>Summary</h4>
        <p>{analysis.summary}</p>
      </div>

      {analysis.key_factors && analysis.key_factors.length > 0 && (
        <div className="analysis-factors">
          <h4>Key Factors</h4>
          <ul>
            {analysis.key_factors.map((f, i) => (
              <li key={i}>{f}</li>
            ))}
          </ul>
        </div>
      )}

      <div className="analysis-raw">
        <details>
          <summary>Raw JSON Response</summary>
          <pre>{JSON.stringify(analysis, null, 2)}</pre>
        </details>
      </div>
    </div>
  )
}
