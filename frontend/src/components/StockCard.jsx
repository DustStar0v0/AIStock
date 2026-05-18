export default function StockCard({ data }) {
  const changeClass = data.change >= 0 ? 'positive' : 'negative'
  const changeSign = data.change >= 0 ? '+' : ''

  return (
    <div className="stock-card">
      <div className="stock-header">
        <h2>{data.ticker}</h2>
        <span className="stock-name">{data.name}</span>
      </div>

      <div className="stock-price-row">
        <span className="price">${data.price}</span>
        <span className={`change ${changeClass}`}>
          {changeSign}{data.change} ({changeSign}{data.change_percent}%)
        </span>
      </div>

      <div className="stock-details">
        <div className="detail-item">
          <span className="label">Volume</span>
          <span className="value">{data.volume?.toLocaleString()}</span>
        </div>
        <div className="detail-item">
          <span className="label">Market Cap</span>
          <span className="value">
            {data.market_cap ? `$${(data.market_cap / 1e9).toFixed(2)}B` : 'N/A'}
          </span>
        </div>
        <div className="detail-item">
          <span className="label">P/E Ratio</span>
          <span className="value">{data.pe_ratio?.toFixed(2) || 'N/A'}</span>
        </div>
        <div className="detail-item">
          <span className="label">52W High</span>
          <span className="value">${data.high_52w || 'N/A'}</span>
        </div>
        <div className="detail-item">
          <span className="label">52W Low</span>
          <span className="value">${data.low_52w || 'N/A'}</span>
        </div>
        <div className="detail-item">
          <span className="label">Sector</span>
          <span className="value">{data.sector}</span>
        </div>
      </div>
    </div>
  )
}
