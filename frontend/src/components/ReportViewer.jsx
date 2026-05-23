import React, { useEffect, useState } from 'react';
import CitationCard from './CitationCard';
import './ReportViewer.css';

const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8080';

function renderInlineMarkdown(text) {
  const parts = [];
  const pattern = /(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`)/g;
  let lastIndex = 0;
  let matchIndex = 0;
  let match;

  while ((match = pattern.exec(text)) !== null) {
    if (match.index > lastIndex) {
      parts.push(text.slice(lastIndex, match.index));
    }

    const token = match[0];
    const key = `inline-${matchIndex}`;
    matchIndex += 1;

    if (token.startsWith('**')) {
      parts.push(<strong key={key}>{token.slice(2, -2)}</strong>);
    } else if (token.startsWith('*')) {
      parts.push(<em key={key}>{token.slice(1, -1)}</em>);
    } else if (token.startsWith('`')) {
      parts.push(<code key={key}>{token.slice(1, -1)}</code>);
    }

    lastIndex = match.index + token.length;
  }

  if (lastIndex < text.length) {
    parts.push(text.slice(lastIndex));
  }

  return parts;
}

function renderSummary(summary) {
  if (!summary) return null;

  const blocks = summary.trim().split(/\n{2,}/);
  const nodes = [];
  let paragraphBuffer = [];

  const flushParagraph = (index) => {
    if (!paragraphBuffer.length) return;

    const paragraphText = paragraphBuffer.join(' ').trim();
    if (paragraphText) {
      nodes.push(
        <p key={`summary-paragraph-${index}`} className="summary-paragraph">
          {renderInlineMarkdown(paragraphText)}
        </p>
      );
    }

    paragraphBuffer = [];
  };

  blocks.forEach((block, blockIndex) => {
    const lines = block.split('\n').map((line) => line.trim()).filter(Boolean);

    lines.forEach((line, lineIndex) => {
      const headingMatch = /^(#{1,6})\s+(.*)$/.exec(line);

      if (headingMatch) {
        flushParagraph(`${blockIndex}-${lineIndex}`);
        const level = Math.min(headingMatch[1].length + 1, 4);
        const HeadingTag = `h${level}`;

        nodes.push(
          <HeadingTag key={`summary-heading-${blockIndex}-${lineIndex}`} className={`summary-heading summary-heading-${level}`}>
            {renderInlineMarkdown(headingMatch[2])}
          </HeadingTag>
        );
        return;
      }

      paragraphBuffer.push(line);
    });

    flushParagraph(`${blockIndex}-end`);
  });

  return nodes;
}

function slugify(value) {
  return value
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '');
}

export default function ReportViewer({ result, topicSlug }) {
  const [isLoading, setIsLoading] = useState(true);
  const [downloadStatus, setDownloadStatus] = useState(null);

  const resolvedTopicSlug =
    topicSlug ||
    result?.report_path?.split('/').pop()?.replace(/\.pdf$/i, '') ||
    result?.report_path?.split('\\').pop()?.replace(/\.pdf$/i, '') ||
    (result?.topic ? slugify(result.topic) : '');

  useEffect(() => {
    const timer = setTimeout(() => setIsLoading(false), 300);
    return () => clearTimeout(timer);
  }, [result]);

  const handleDownloadPDF = () => {
    if (!resolvedTopicSlug) return;

    setDownloadStatus({ type: 'info', message: 'Starting download...' });

    const base = (typeof API_BASE_URL === 'string' && API_BASE_URL) || window.location.origin;
    const reportUrl = `${base.replace(/\/$/, '')}/report/${resolvedTopicSlug}`;
    const a = document.createElement('a');
    a.href = reportUrl;
    a.download = `${resolvedTopicSlug}.pdf`;
    a.style.display = 'none';
    a.rel = 'noopener noreferrer';
    document.body.appendChild(a);
    a.click();
    a.remove();

    setDownloadStatus({ type: 'success', message: 'Download started' });
    setTimeout(() => setDownloadStatus(null), 3000);
  };

  if (isLoading) {
    return (
      <div className="report-viewer-container">
        <div className="skeleton skeleton-title"></div>
        <div className="skeleton skeleton-text"></div>
        <div className="skeleton skeleton-text"></div>
      </div>
    );
  }

  return (
    <div className="report-viewer-container">
      {downloadStatus && (
        <div className={`download-toast toast-${downloadStatus.type}`}>
          {downloadStatus.message}
        </div>
      )}
      <div className="report-header">
        <h1 className="report-title">{result.topic}</h1>
        <button
          className="download-button"
          onClick={handleDownloadPDF}
          disabled={!resolvedTopicSlug}
        >
          {'📥'} Download PDF
        </button>
      </div>

      {/* Summary Section */}
      <section className="report-section">
        <h2 className="section-title">Executive Summary</h2>
        <div className="summary-content">
          {renderSummary(result.summary)}
        </div>
      </section>

      {/* Key Claims Section */}
      {result.key_claims && result.key_claims.length > 0 && (
        <section className="report-section">
          <h2 className="section-title">Key Findings</h2>
          <div className="claims-grid">
            {result.key_claims.map((claim, idx) => (
              <div key={idx} className="claim-card">
                <div className="claim-badge">{idx + 1}</div>
                <p className="claim-text">{claim}</p>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* Fact Check Results Section */}
      {result.fact_check_results && result.fact_check_results.length > 0 && (
        <section className="report-section">
          <h2 className="section-title">Fact Check Results</h2>
          <div className="fact-checks">
            {result.fact_check_results.map((check, idx) => (
              <div key={idx} className="fact-check-item">
                <div className="fact-check-header">
                  <p className="claim-text">{check.claim}</p>
                  <div className={`verdict-badge verdict-${check.verdict}`}>
                    {check.verdict === 'supported' && '✓ Supported'}
                    {check.verdict === 'contradicted' && '✗ Contradicted'}
                    {check.verdict === 'unverified' && '? Unverified'}
                  </div>
                </div>

                <div className="confidence-section">
                  <label className="confidence-label">
                    Confidence Score
                  </label>
                  <div className="confidence-bar">
                    <div
                      className="confidence-fill"
                      style={{
                        width: `${(check.confidence || 0) * 100}%`,
                        background: `hsl(${(check.confidence || 0) * 120}, 70%, 50%)`
                      }}
                    ></div>
                  </div>
                  <span className="confidence-value">
                    {Math.round((check.confidence || 0) * 100)}%
                  </span>
                </div>

                {check.explanation && (
                  <p className="fact-explanation">{check.explanation}</p>
                )}

                {check.sources && check.sources.length > 0 && (
                  <div className="sources-list">
                    <p className="sources-label">Supporting Sources:</p>
                    <ul>
                      {check.sources.map((source, sidx) => (
                        <li key={sidx}>
                          <a href={source} target="_blank" rel="noopener noreferrer" className="source-link">   
                            {source}
                          </a>
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>
            ))}
          </div>
        </section>
      )}

      {/* Citations Section */}
      {result.citations && result.citations.length > 0 && (
        <section className="report-section">
          <h2 className="section-title">Citations & Sources</h2>
          <div className="citations-grid">
            {result.citations.map((citation, idx) => (
              <CitationCard
                key={idx}
                title={citation.title}
                url={citation.url}
                domain={citation.domain}
              />
            ))}
          </div>
        </section>
      )}

      {/* Report Path */}
      {result.report_path && (
        <div className="report-meta">
          <p className="meta-text">
            {'📄'} Report saved to: <code>{result.report_path}</code>
          </p>
        </div>
      )}
    </div>
  );
}
