import React, { useState } from 'react';
import './CitationCard.css';

export default function CitationCard({ title, url, domain }) {
  const [isHovered, setIsHovered] = useState(false);

  const getDomainColor = (domain) => {
    const colors = [
      '#3b82f6',
      '#8b5cf6',
      '#ec4899',
      '#f59e0b',
      '#10b981',
      '#06b6d4',
    ];
    let hash = 0;
    for (let i = 0; i < domain.length; i++) {
      hash = domain.charCodeAt(i) + ((hash << 5) - hash);
    }
    return colors[Math.abs(hash) % colors.length];
  };

  return (
    <div
      className="citation-card"
      onMouseEnter={() => setIsHovered(true)}
      onMouseLeave={() => setIsHovered(false)}
    >
      <div className="citation-header">
        <div
          className="domain-badge"
          style={{ background: getDomainColor(domain || '') }}
        >
          {domain ? domain.split('.')[0].toUpperCase().slice(0, 2) : 'N/A'}
        </div>
        <div className="citation-meta">
          <p className="domain-name">{domain || 'Unknown'}</p>
        </div>
      </div>

      <h3 className="citation-title">{title}</h3>

      <a
        href={url}
        target="_blank"
        rel="noopener noreferrer"
        className="citation-url"
        title={url}
      >
        {url.length > 45 ? url.slice(0, 42) + '...' : url}
      </a>

      <div className="citation-footer">
        <span className="external-icon">🔗</span>
        <span className="link-label">Open Source</span>
      </div>
    </div>
  );
}
